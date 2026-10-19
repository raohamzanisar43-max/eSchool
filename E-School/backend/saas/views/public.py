"""Public endpoints: catalogue, policies, authentication, public request forms and the payment webhook."""
import datetime as dt
import hashlib
import json
import secrets
import uuid

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import transaction
from django.middleware.csrf import get_token

from ..api import fail, iso, now, to_dict, validate
from ..audit import audit
from ..models import (Acceptance, Cancellation, Integration, Membership, OrgContact, Organization, Payment, PaymentEvent, PlanPrice, PolicyDocument,
                      PrivacyRequest, Product, User)
from ..notify import notify_staff, send_email
from ..payments import sign_webhook, verify_webhook_signature
from ..permissions import STAFF_PERMISSIONS, create_org_roles, memberships_for, portal_role, require_user
from ..products import PRODUCTS
from ..rules import reject_card_data
from ..services.billing import current_policy, mark_payment_paid, next_number, quote_plan_price
from ..services.refunds import REFUND_REASONS, find_payment_by_ref, kind_for, open_refund_case
from ..urls_registry import router

SIGNUP_POLICIES = ['terms', 'privacy']
ORG_TYPES = ['school', 'law_firm', 'business', 'other']


def policy_summary(p):
    return {'id': str(p.id), 'type': p.type, 'version': p.version, 'title': p.title, 'effective_date': iso(p.effective_date),
            'summary_of_changes': p.summary_of_changes}


def pending_policies(org_id):
    """Material policy changes not yet accepted by the organization (FR-29)."""
    out = []
    for p in filter(None, map(current_policy, ['terms', 'privacy', 'refund'])):
        if p.material_change and not Acceptance.objects.filter(organization_id=org_id, policy_document=p).exists():
            out.append(policy_summary(p))
    return out


def password_errors(password, user=None):
    try:
        validate_password(password, user)
    except ValidationError as e:
        fail(422, ' '.join(e.messages), {'password': ' '.join(e.messages)})


def start_session(request, user):
    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    request.session['login_at'] = now().timestamp()


@router.get('/api/health')
def health(ctx):
    return {'ok': True}


@router.get('/api/auth/csrf')
def csrf(ctx):
    return {'csrfToken': get_token(ctx.request)}


@router.get('/api/public/operator')
def operator(ctx):
    return {**settings.NOVU['OPERATOR'], 'paymentMode': settings.NOVU['PAYMENTS']['MODE']}


@router.get('/api/public/catalog')
def catalog(ctx):
    products = []
    for product in Product.objects.filter(status='active').order_by('code'):
        prices = PlanPrice.objects.select_related('plan').filter(plan__product=product, plan__status='active', active=True).order_by('amount')
        products.append({**to_dict(product), 'plans': [{
            'id': str(p.id), 'plan_id': str(p.plan_id), 'code': p.plan.code, 'name': p.plan.name, 'description': p.plan.description,
            'currency': p.currency, 'amount': p.amount, 'setup_fee': p.setup_fee, 'interval_months': p.interval_months, 'tax_rate_bp': p.tax_rate_bp,
            'tax_label': p.tax_label, 'user_limit': p.user_limit, 'record_limit': p.record_limit, 'features': p.features,
            'support_commitment': p.support_commitment, 'first_charge': quote_plan_price(p, True)['total'], 'renewal_amount': quote_plan_price(p, True)['renewal_amount'],
        } for p in prices]})
    order = list(PRODUCTS)
    products.sort(key=lambda p: order.index(p['code']) if p['code'] in order else 99)
    return {'products': products}


@router.get('/api/public/policies')
def policies(ctx):
    return [to_dict(p, exclude=('body',)) for p in PolicyDocument.objects.filter(status__in=['published', 'retired']).order_by('type', '-published_at')]


@router.get('/api/public/policies/<str:policy_type>')
def policy(ctx):
    policy_type, version = ctx.params['policy_type'], ctx.query.get('version')
    doc = (PolicyDocument.objects.filter(type=policy_type, version=version, status__in=['published', 'retired']).first() if version
           else current_policy(policy_type))
    if not doc:
        fail(404, 'Policy not found.')
    versions = PolicyDocument.objects.filter(type=policy_type, status__in=['published', 'retired']).order_by('-published_at').values('version', 'effective_date', 'status')
    return {**to_dict(doc), 'versions': list(versions), 'operator': settings.NOVU['OPERATOR']}


@router.get('/api/public/integrations')
def integrations(ctx):
    return [to_dict(i, exclude=('id', 'notice_policy_type')) for i in Integration.objects.order_by('category', 'name')]


@router.get('/api/public/refund-reasons')
def refund_reasons(ctx):
    return REFUND_REASONS


# ---------- Authentication ----------
@router.post('/api/auth/signup')
def signup(ctx):
    body = validate(ctx.body, {'name': 'string!', 'email': 'email!', 'password': 'string!', 'organization_name': 'string!', 'org_type': ORG_TYPES, 'accepted_policy_ids': 'any'})
    password_errors(body['password'])
    if User.objects.filter(email__iexact=body['email']).exists():
        fail(409, 'An account with this email already exists. Please sign in.')
    required = [current_policy(t) for t in SIGNUP_POLICIES]
    accepted = {str(i) for i in (body['accepted_policy_ids'] or [])}
    if any(str(p.id) not in accepted for p in required):
        fail(422, 'Please accept the Terms and Privacy Policy to continue.')
    with transaction.atomic():
        user = User.objects.create_user(body['email'], body['name'], body['password'])
        org = Organization.objects.create(legal_name=body['organization_name'], org_type=body['org_type'] or 'school')
        roles = create_org_roles(org)
        Membership.objects.create(user=user, organization=org, role=roles['Owner'])
        OrgContact.objects.create(organization=org, kind='owner', name=body['name'], email=body['email'])
        for p in required:
            Acceptance.objects.create(organization=org, user=user, policy_document=p, ip=ctx.ip, user_agent=ctx.user_agent)
        ctx.user = user
        audit(ctx, 'org.created', org.id, 'organization', org.id, {'policies': [f'{p.type}@{p.version}' for p in required]})
    start_session(ctx.request, user)
    return {'ok': True, 'organization_id': str(org.id)}


@router.post('/api/auth/login')
def sign_in(ctx):
    body = validate(ctx.body, {'email': 'email!', 'password': 'string!', 'portal_role': ['admin', 'employee', 'student', 'guardian']})
    key = f"login:{ctx.ip}:{body['email']}"
    attempts = cache.get(key, 0)
    if attempts >= 8:
        fail(429, 'Too many sign-in attempts. Please wait 15 minutes and try again.')
    user = authenticate(ctx.request, username=body['email'], password=body['password'])
    if not user:
        cache.set(key, attempts + 1, 15 * 60)
        audit(ctx, 'auth.login_failed', context={'email': body['email']})
        fail(401, 'Email or password is incorrect.')
    selected_role = body.get('portal_role')
    if not user.staff_role:
        memberships = memberships_for(user)
        if selected_role and not any(m['portal_role'] == selected_role for m in memberships):
            fail(403, 'This account is not set up for the selected role. Choose the role assigned by your school.')
        if not selected_role and memberships:
            fail(422, 'Choose your role to continue.', {'portal_role': 'Select Admin, Employee / Teacher, Student, or Guardian.'})
    cache.delete(key)
    start_session(ctx.request, user)
    if selected_role:
        ctx.request.session['portal_role'] = selected_role
    ctx.user = user
    audit(ctx, 'auth.login', target_type='user', target_id=user.id)
    return {'ok': True, 'staff': bool(user.staff_role)}


@router.post('/api/auth/logout')
def sign_out(ctx):
    logout(ctx.request)
    return {'ok': True}


@router.get('/api/auth/me')
def me(ctx):
    get_token(ctx.request)  # make sure the CSRF cookie is set for the SPA
    if not ctx.user:
        return {'user': None}
    selected_role = ctx.request.session.get('portal_role')
    memberships = [{**m, 'pending_policies': pending_policies(m['organization_id']) if 'org.manage' in m['permissions'] else []}
                   for m in memberships_for(ctx.user) if not selected_role or m['portal_role'] == selected_role]
    u = ctx.user
    return {'user': {'id': str(u.id), 'email': u.email, 'name': u.name, 'staff_role': u.staff_role}, 'portal_role': selected_role, 'memberships': memberships,
            'staff_permissions': STAFF_PERMISSIONS.get(u.staff_role, [])}


@router.post('/api/auth/password')
def change_password(ctx):
    user = require_user(ctx)
    body = validate(ctx.body, {'current_password': 'string!', 'new_password': 'string!'})
    if not user.check_password(body['current_password']):
        fail(422, 'Current password is incorrect.', {'current_password': 'Incorrect.'})
    password_errors(body['new_password'], user)
    user.set_password(body['new_password'])
    user.save()
    update_session_auth_hash(ctx.request, user)
    audit(ctx, 'auth.password_changed', target_type='user', target_id=user.id)
    return {'ok': True}


# ---------- Public cancellation request (FR-08) ----------
@router.post('/api/public/cancellations')
def public_cancellation(ctx):
    body = validate(ctx.body, {'organization_name': 'string!', 'product_code': list(PRODUCTS), 'account_email': 'email!', 'invoice_ref': 'string!', 'reason': 'text'})
    if not body['product_code']:
        fail(422, 'Choose the product.', {'product_code': 'Required.'})
    reject_card_data({'invoice_ref': body['invoice_ref'], 'reason': body['reason']})
    payment = find_payment_by_ref(body['invoice_ref'])
    sub = payment.invoice.subscription if payment else None
    c = Cancellation.objects.create(
        organization_id=sub.organization_id if sub else None, subscription=sub, channel='support_form', organization_name=body['organization_name'],
        product_code=body['product_code'], account_email=body['account_email'], invoice_ref=body['invoice_ref'], reason=body['reason'],
        acknowledged_at=now(), status='submitted')
    audit(ctx, 'cancellation.submitted', c.organization_id, 'cancellation', c.id, {'channel': 'support_form', 'matched': bool(sub)})
    send_email(body['account_email'], 'We received your cancellation request',
               f"We received your request to cancel {PRODUCTS[body['product_code']]['name']} for {body['organization_name']} on {c.submitted_at:%d %b %Y}.\n"
               'We will verify it and confirm the effective date. Requests received before your renewal date stop the next renewal charge.')
    notify_staff('support', 'New cancellation request', f"{body['organization_name']} ({body['account_email']}), ref {body['invoice_ref']}.")
    return {'id': str(c.id), 'submitted_at': iso(c.submitted_at)}


# ---------- Public refund request (FR-10) ----------
@router.post('/api/public/refunds')
def public_refund(ctx):
    body = validate(ctx.body, {'transaction_ref': 'string!', 'transaction_date': 'date!', 'product_code': list(PRODUCTS), 'account_email': 'email!',
                               'reason_code': list(REFUND_REASONS), 'description': 'text!'})
    if not body['reason_code']:
        fail(422, 'Choose a reason.', {'reason_code': 'Required.'})
    reject_card_data({'transaction_ref': body['transaction_ref'], 'description': body['description']})
    payment = find_payment_by_ref(body['transaction_ref'])
    case = open_refund_case(ctx, payment.organization_id if payment else None, payment, kind_for(payment), body['reason_code'], body['description'],
                            body['account_email'], body['transaction_ref'], body['transaction_date'], body['product_code'])
    return {'number': case.number, 'response_due': iso(case.response_due)}


# ---------- Privacy requests (FR-21) ----------
def _otp_hash(code):
    return hashlib.sha256(code.encode()).hexdigest()


@router.post('/api/public/privacy-requests')
def privacy_request(ctx):
    body = validate(ctx.body, {'requester_name': 'string!', 'requester_email': 'email!', 'type': ['access', 'correction', 'deletion'], 'description': 'text!',
                               'organization_name': 'string'})
    if not body['type']:
        fail(422, 'Choose a request type.', {'type': 'Required.'})
    reject_card_data({'description': body['description']})
    code = f'{secrets.randbelow(900000) + 100000}'
    pr = PrivacyRequest.objects.create(number=next_number('privacy', 'PR'), **body, otp_hash=_otp_hash(code),
                                       otp_expires_at=now() + dt.timedelta(minutes=30), status='awaiting_verification')
    audit(ctx, 'privacy.submitted', target_type='privacy_request', target_id=pr.id, context={'type': body['type']})
    send_email(body['requester_email'], f'Verify your privacy request {pr.number}',
               f'Your verification code is {code}. It expires in 30 minutes.\nIf you did not make this request, ignore this email.')
    return {'id': str(pr.id), 'number': pr.number}


@router.post('/api/public/privacy-requests/<uuid:request_id>/verify')
def verify_privacy_request(ctx):
    body = validate(ctx.body, {'code': 'string!'})
    pr = PrivacyRequest.objects.filter(id=ctx.params['request_id']).first()
    if not pr or pr.verification_status == 'verified':
        fail(404, 'Request not found or already verified.')
    if not (pr.otp_expires_at > now() and pr.otp_hash and secrets.compare_digest(_otp_hash(body['code']), pr.otp_hash)):
        fail(422, 'That code is incorrect or has expired.', {'code': 'Incorrect or expired.'})
    pr.verification_status, pr.verified_at, pr.status, pr.otp_hash = 'verified', now(), 'received', None
    pr.save()
    audit(ctx, 'privacy.verified', target_type='privacy_request', target_id=pr.id)
    notify_staff('support', f'Privacy request {pr.number} verified', f'{pr.type} request from {pr.requester_email}.')
    send_email(pr.requester_email, f'Privacy request {pr.number} received',
               'Thank you — your identity is verified. We will determine who controls the records you asked about and respond, '
               'or direct you to the organization that controls them.')
    return {'ok': True, 'number': pr.number}


# ---------- Payment webhook (FR-17) ----------
@router.post('/api/payments/webhook', csrf=False)
def webhook(ctx):
    return handle_webhook(ctx, ctx.request.body, ctx.request.headers.get('X-Sfpy-Signature'))


def _sandbox_only():
    if settings.NOVU['PAYMENTS']['MODE'] != 'sandbox_local':
        fail(404, 'Not available.')


@router.get('/api/payments/sandbox/<uuid:payment_id>')
def sandbox_payment(ctx):
    _sandbox_only()
    p = Payment.objects.select_related('invoice').filter(id=ctx.params['payment_id']).first() or fail(404, 'Payment not found.')
    return {'id': str(p.id), 'amount': p.amount, 'currency': p.currency, 'reference': p.reference, 'status': p.status, 'invoice_number': p.invoice.number}


@router.post('/api/payments/sandbox/<uuid:payment_id>/complete')
def sandbox_complete(ctx):
    _sandbox_only()
    payment = Payment.objects.filter(id=ctx.params['payment_id']).first() or fail(404, 'Payment not found.')
    payload = json.dumps({'event_id': str(uuid.uuid4()), 'type': 'payment.failed' if ctx.body.get('outcome') == 'fail' else 'payment.succeeded',
                          'data': {'reference': payment.reference, 'tracker': payment.gateway_ref, 'amount': payment.amount, 'currency': payment.currency}}).encode()
    return handle_webhook(ctx, payload, sign_webhook(payload))


def handle_webhook(ctx, raw, signature):
    if not verify_webhook_signature(raw, signature):
        fail(401, 'Invalid signature.')
    try:
        event = json.loads(raw)
    except ValueError:
        fail(400, 'Invalid JSON.')
    data = event.get('data') or {}
    if PaymentEvent.objects.filter(event_key=event.get('event_id')).exists():
        return {'ok': True, 'duplicate': True}
    payment = (Payment.objects.filter(reference=data.get('reference')).first()
               or (Payment.objects.filter(gateway_ref=data['tracker']).first() if data.get('tracker') else None))
    PaymentEvent.objects.create(payment=payment, gateway='safepay', event_key=event.get('event_id'),
                                payload={'type': event.get('type'), 'reference': data.get('reference'), 'amount': data.get('amount')})
    if not payment:
        return {'ok': True, 'ignored': 'unknown payment'}
    ctx.user, ctx.actor_type = None, 'gateway'
    if event.get('type') == 'payment.succeeded':
        if data.get('amount') != payment.amount:
            audit(ctx, 'payment.amount_mismatch', payment.organization_id, 'payment', payment.id, {'expected': payment.amount, 'got': data.get('amount')})
            notify_staff('billing', 'Payment amount mismatch', f"Payment {payment.reference} reported {data.get('amount')}, expected {payment.amount}.")
            return {'ok': True, 'flagged': True}
        mark_payment_paid(ctx, payment.id, gateway_ref=data.get('tracker'))
    elif event.get('type') == 'payment.failed' and payment.status == 'pending':
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        audit(ctx, 'payment.failed', payment.organization_id, 'payment', payment.id)
    return {'ok': True}

