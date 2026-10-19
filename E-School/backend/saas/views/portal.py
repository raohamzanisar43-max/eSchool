"""Customer portal endpoints. Every query is scoped to the caller's active organization."""
import base64
import binascii
import datetime as dt
import secrets
import uuid

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Count, ProtectedError
from django.http import FileResponse

from ..api import fail, iso, now, to_dict, validate
from ..audit import audit
from ..models import (Acceptance, AuditEvent, Cancellation, ExportJob, Integration, Invoice, Membership, Order, OrgContact, OrgIntegration, OrgRole,
                      Organization, Payment, PrivacyRequest, Record, RefundCase, RetentionSchedule, StoredFile, Subscription, Ticket, TicketMessage,
                      User, Feedback)
from ..notify import notify_staff, send_email
from ..permissions import ORG_PERMISSIONS, require_org
from ..products import PRODUCTS
from ..rules import reject_card_data
from ..services.billing import (ACCESS_STATUSES, REQUIRED_ORDER_POLICIES, accept_order, apply_cancellation_to_subscription, checkout_for,
                                create_payment, create_self_serve_order, current_policy, disclosure_for, has_access, next_number)
from ..services.data import export_organization
from ..services.refunds import REFUND_REASONS, customer_reply, kind_for, open_refund_case
from ..urls_registry import router
from .public import pending_policies


SCHOOL_RECORD_PERMISSIONS = {
    'student': ('students.read', 'students.manage'), 'guardian': ('students.read', 'students.manage'),
    'staff': ('students.read', 'students.manage'), 'attendance': ('attendance.read', 'attendance.manage'),
    'fee': ('fees.read', 'fees.manage'), 'fee_structure': ('fees.read', 'fees.manage'),
    'fee_discount': ('fees.read', 'fees.manage'), 'fee_carry_forward': ('fees.read', 'fees.manage'),
    'class': ('academics.read', 'academics.manage'), 'subject': ('academics.read', 'academics.manage'),
    'timetable': ('academics.read', 'academics.manage'), 'homework': ('academics.read', 'academics.manage'),
    'live_class': ('academics.read', 'academics.manage'), 'exam': ('exams.read', 'exams.manage'),
    'class_test': ('exams.read', 'exams.manage'), 'question_paper': ('exams.read', 'exams.manage'),
    'result': ('exams.read', 'results.manage'), 'account': ('finance.read', 'finance.manage'),
    'store_item': ('finance.read', 'finance.manage'), 'salary': ('payroll.read', 'payroll.manage'),
    'communication': ('communications.read', 'communications.manage'), 'message': ('communications.read', 'communications.manage'),
    'event': ('communications.read', 'communications.manage'), 'report': ('reports.read', 'reports.read'),
    'certificate': ('reports.read', 'reports.read'), 'behavior': ('students.read', 'students.manage'),
    'sms_service': ('integrations.manage', 'integrations.manage'),
    'school_branding': ('reports.read', 'org.manage'), 'academic_session': ('academics.read', 'academics.manage'),
}


def require_record_access(ctx, product, record_type, write=False):
    access = require_org(ctx)
    if product == 'digital_school' and record_type in SCHOOL_RECORD_PERMISSIONS:
        read_permission, write_permission = SCHOOL_RECORD_PERMISSIONS[record_type]
        allowed = access.can(write_permission) if write else access.can(read_permission) or access.can('records.read')
        if not allowed:
            fail(403, 'Your role does not allow this school record action.')
    elif not access.can('records.write' if write else 'records.read'):
        fail(403, 'Your role does not allow this record action.')
    return access

DEFAULT_SEATS_WITHOUT_PLAN = 5
TICKET_KINDS = ['support', 'service_fault', 'security', 'incident', 'billing']


def _live_orders(org_id):
    return Order.objects.filter(id__in=Subscription.objects.filter(organization_id=org_id, status__in=ACCESS_STATUSES).values('order_id'))


def seat_limit(org_id):
    limits = [o.limits.get('users') for o in _live_orders(org_id) if o.limits.get('users')]
    return max(limits) if limits else DEFAULT_SEATS_WITHOUT_PLAN


def record_limit(org_id, product_code):
    order = _live_orders(org_id).filter(product__code=product_code).first()
    return (order.limits or {}).get('records') if order else None


def definition(product, record_type):
    d = PRODUCTS.get(product, {}).get('records', {}).get(record_type)
    if not d:
        fail(404, 'Unknown record type.')
    return d


def clean_record(d, data):
    out, errors = {}, {}
    for field in d['fields']:
        value = (data or {}).get(field['key'])
        if isinstance(value, str):
            value = value.strip()
        if value in (None, ''):
            if field.get('required'):
                errors[field['key']] = 'Required.'
            continue
        kind = field['type']
        try:
            if kind == 'number':
                value = float(value)
                value = int(value) if value.is_integer() else value
            elif kind == 'date':
                dt.date.fromisoformat(str(value)[:10])
            elif kind == 'email' and '@' not in str(value):
                raise ValueError
            elif kind == 'select' and value not in field['options']:
                errors[field['key']] = 'Choose an option.'
                continue
        except (TypeError, ValueError):
            errors[field['key']] = {'number': 'Must be a number.', 'date': 'Enter a valid date.', 'email': 'Enter a valid email.'}[kind]
            continue
        if len(str(value)) > (10000 if kind == 'longtext' else 300):
            errors[field['key']] = 'Too long.'
            continue
        out[field['key']] = value
    if errors:
        fail(422, 'Please check the highlighted fields.', errors)
    return out


def record_json(r):
    return {'id': str(r.id), **r.data, 'created_at': iso(r.created_at), 'updated_at': iso(r.updated_at)}


def subscription_json(s):
    return to_dict(s, product_name=s.product.name, product_code=s.product.code, renewal_amount=s.order.renewal_amount, currency=s.order.currency,
                   renewal_period_months=s.order.renewal_period_months)


def order_detail(org_id, order_id):
    order = Order.objects.select_related('product').filter(id=order_id, organization_id=org_id).first() or fail(404, 'Order not found.')
    lines = list(order.lines.all())
    acceptances = list(Acceptance.objects.filter(order=order).select_related('user', 'policy_document').order_by('policy_document__type'))
    required = [p for p in map(current_policy, REQUIRED_ORDER_POLICIES) if p] if order.status == 'pending_acceptance' else []
    return to_dict(order, product_name=order.product.name, product_code=order.product.code,
                   lines=[to_dict(line) for line in lines],
                   disclosure=acceptances[0].disclosure_snapshot if acceptances else disclosure_for(order, lines),
                   acceptances=[{'accepted_at': iso(a.accepted_at), 'accepted_by': a.user.name, 'type': a.policy_document.type, 'version': a.policy_document.version,
                                 'title': a.policy_document.title, 'effective_date': iso(a.policy_document.effective_date)} for a in acceptances],
                   required_policies=[{'id': str(p.id), 'type': p.type, 'version': p.version, 'title': p.title, 'effective_date': iso(p.effective_date)} for p in required])


@router.get('/api/portal/overview')
def overview(ctx):
    access = require_org(ctx, allow_restricted=True)
    org_id = access.org_id
    subs = Subscription.objects.filter(organization_id=org_id).select_related('product', 'order').order_by('-activated_at')
    return {
        'organization': to_dict(Organization.objects.get(id=org_id)), 'role': access.membership['role_name'], 'permissions': access.membership['permissions'],
        'subscriptions': [subscription_json(s) for s in subs],
        'pending_orders': [{'id': str(o.id), 'status': o.status, 'total': o.total, 'currency': o.currency, 'product_name': o.product.name}
                           for o in Order.objects.filter(organization_id=org_id, status__in=['pending_acceptance', 'pending_payment']).select_related('product')],
        'open_invoices': [{'id': str(i.id), 'number': i.number, 'total': i.total, 'currency': i.currency, 'due_at': iso(i.due_at)}
                          for i in Invoice.objects.filter(organization_id=org_id, status='open')],
        'pending_policies': pending_policies(org_id),
        'open_tickets': Ticket.objects.filter(organization_id=org_id).exclude(status__in=['resolved', 'closed']).count(),
    }


# ---------- Organization (FR-04) ----------
@router.patch('/api/portal/org')
def update_org(ctx):
    org_id = require_org(ctx, 'org.manage').org_id
    body = validate(ctx.body, {'legal_name': 'string!', 'org_type': ['school', 'law_firm', 'business', 'other']})
    Organization.objects.filter(id=org_id).update(legal_name=body['legal_name'], **({'org_type': body['org_type']} if body['org_type'] else {}))
    audit(ctx, 'org.updated', org_id, 'organization', org_id, body)


@router.get('/api/portal/contacts')
def contacts(ctx):
    return [to_dict(c) for c in OrgContact.objects.filter(organization_id=require_org(ctx, 'org.manage').org_id)]


@router.post('/api/portal/contacts')
def add_contact(ctx):
    org_id = require_org(ctx, 'org.manage').org_id
    body = validate(ctx.body, {'kind': ['owner', 'billing', 'technical', 'privacy'], 'name': 'string', 'email': 'email!', 'phone': 'string'})
    if not body['kind']:
        fail(422, 'Choose a contact type.', {'kind': 'Required.'})
    contact = OrgContact.objects.create(organization_id=org_id, **body)
    audit(ctx, 'org.contact_added', org_id, 'org_contact', contact.id, {'kind': body['kind']})
    return to_dict(contact)


@router.delete('/api/portal/contacts/<uuid:contact_id>')
def remove_contact(ctx):
    org_id = require_org(ctx, 'org.manage').org_id
    OrgContact.objects.filter(id=ctx.params['contact_id'], organization_id=org_id).delete()
    audit(ctx, 'org.contact_removed', org_id, 'org_contact', ctx.params['contact_id'])


@router.get('/api/portal/activity')
def activity(ctx):
    org_id = require_org(ctx, 'org.manage').org_id
    events = list(AuditEvent.objects.filter(organization_id=org_id).order_by('-seq')[:200])
    names = dict(User.objects.filter(id__in={e.actor_id for e in events if e.actor_id}).values_list('id', 'name'))
    names = {str(k): v for k, v in names.items()}
    return [{'seq': e.seq, 'at': iso(e.at), 'actor_type': e.actor_type, 'actor_name': names.get(e.actor_id), 'event': e.event,
             'target_type': e.target_type, 'ip': e.ip} for e in events]


# ---------- Team and roles (FR-05) ----------
def role_json(r):
    return to_dict(r)


@router.get('/api/portal/members')
def members(ctx):
    org_id = require_org(ctx, 'members.manage').org_id
    return {
        'members': [{'id': str(m.id), 'status': m.status, 'created_at': iso(m.created_at), 'role_id': str(m.role_id), 'name': m.user.name,
                     'email': m.user.email, 'role_name': m.role.name}
                    for m in Membership.objects.filter(organization_id=org_id).select_related('user', 'role').order_by('created_at')],
        'roles': [role_json(r) for r in OrgRole.objects.filter(organization_id=org_id).order_by('-system', 'name')],
        'permissions': ORG_PERMISSIONS, 'seat_limit': seat_limit(org_id),
    }


@router.post('/api/portal/members')
def add_member(ctx):
    org_id = require_org(ctx, 'members.manage').org_id
    body = validate(ctx.body, {'name': 'string!', 'email': 'email!', 'role_id': 'string!'})
    role = OrgRole.objects.filter(id=body['role_id'], organization_id=org_id).first() if _is_uuid(body['role_id']) else None
    if not role:
        fail(422, 'Choose a role.', {'role_id': 'Choose a role.'})
    if Membership.objects.filter(organization_id=org_id, status='active').count() >= seat_limit(org_id):
        fail(409, f'Your plan allows {seat_limit(org_id)} users. Remove a user or upgrade your plan.')
    temporary_password = None
    with transaction.atomic():
        user = User.objects.filter(email__iexact=body['email']).first()
        if not user:
            temporary_password = secrets.token_urlsafe(12)
            user = User.objects.create_user(body['email'], body['name'], temporary_password)
        elif user.staff_role:
            fail(409, 'Staff accounts cannot join customer organizations.')
        existing = Membership.objects.filter(user=user, organization_id=org_id).first()
        if existing and existing.status == 'active':
            fail(409, 'This person is already a member.')
        if existing:
            existing.status, existing.role = 'active', role
            existing.save()
        else:
            Membership.objects.create(user=user, organization_id=org_id, role=role)
        audit(ctx, 'member.added', org_id, 'user', user.id, {'role_id': str(role.id)})
    send_email(body['email'], 'You have been added to an organization',
               f"{ctx.user.name} added you to their organization. Sign in to get started."
               + (' Your administrator will share a temporary password with you — change it after signing in.' if temporary_password else ''),
               organization=org_id)
    return {'ok': True, 'temporary_password': temporary_password}


def _is_uuid(value):
    try:
        uuid.UUID(str(value))
        return True
    except ValueError:
        return False


@router.patch('/api/portal/members/<uuid:member_id>')
def update_member(ctx):
    access = require_org(ctx, 'members.manage')
    org_id = access.org_id
    body = validate(ctx.body, {'role_id': 'string', 'status': ['active', 'disabled']})
    m = Membership.objects.select_related('role').filter(id=ctx.params['member_id'], organization_id=org_id).first() or fail(404, 'Member not found.')
    role = m.role
    if body['role_id']:
        role = (OrgRole.objects.filter(id=body['role_id'], organization_id=org_id).first() if _is_uuid(body['role_id']) else None) or fail(422, 'Unknown role.')
    losing_owner = m.role.name == 'Owner' and (role.name != 'Owner' or body['status'] == 'disabled')
    if losing_owner and Membership.objects.filter(organization_id=org_id, role__name='Owner', status='active').count() <= 1:
        fail(409, 'An organization needs at least one active Owner.')
    if role.name == 'Owner' and m.role.name != 'Owner' and not access.can('billing.manage'):
        fail(403, 'Only an Owner can appoint another Owner.')
    m.role = role
    if body['status']:
        m.status = body['status']
    m.save()
    audit(ctx, 'member.updated', org_id, 'membership', m.id, body)


@router.post('/api/portal/roles')
def create_role(ctx):
    org_id = require_org(ctx, 'members.manage').org_id
    body = validate(ctx.body, {'name': 'string!', 'permissions': 'any'})
    permissions = sorted({p for p in (body['permissions'] or []) if p in ORG_PERMISSIONS})
    if not permissions:
        fail(422, 'Choose at least one permission.')
    role = OrgRole.objects.create(organization_id=org_id, name=body['name'], permissions=permissions)
    audit(ctx, 'role.created', org_id, 'org_role', role.id, {'permissions': permissions})


@router.delete('/api/portal/roles/<uuid:role_id>')
def delete_role(ctx):
    org_id = require_org(ctx, 'members.manage').org_id
    role = OrgRole.objects.filter(id=ctx.params['role_id'], organization_id=org_id).first() or fail(404, 'Role not found.')
    if role.system:
        fail(409, 'Built-in roles cannot be deleted.')
    try:
        role.delete()
    except ProtectedError:
        fail(409, 'Reassign members with this role first.')
    audit(ctx, 'role.deleted', org_id, 'org_role', ctx.params['role_id'])


# ---------- Orders and checkout (FR-01, FR-02, FR-03, FR-07) ----------
@router.get('/api/portal/orders')
def orders(ctx):
    org_id = require_org(ctx, 'billing.view', allow_restricted=True).org_id
    return [{'id': str(o.id), 'status': o.status, 'source': o.source, 'total': o.total, 'currency': o.currency, 'auto_renew': o.auto_renew,
             'created_at': iso(o.created_at), 'product_name': o.product.name}
            for o in Order.objects.filter(organization_id=org_id).select_related('product').order_by('-created_at')]


@router.post('/api/portal/orders')
def create_order(ctx):
    org_id = require_org(ctx, 'billing.manage').org_id
    body = validate(ctx.body, {'plan_price_id': 'string!', 'auto_renew': 'bool'})
    if not _is_uuid(body['plan_price_id']):
        fail(404, 'That plan is no longer available.')
    order = create_self_serve_order(ctx, org_id, body['plan_price_id'], body['auto_renew'])
    audit(ctx, 'order.created', org_id, 'order', order.id)
    return order_detail(org_id, order.id)


@router.get('/api/portal/orders/<uuid:order_id>')
def get_order(ctx):
    return order_detail(require_org(ctx, 'billing.view', allow_restricted=True).org_id, ctx.params['order_id'])


@router.post('/api/portal/orders/<uuid:order_id>/accept')
def accept(ctx):
    org_id = require_org(ctx, 'billing.manage').org_id
    body = validate(ctx.body, {'accepted_policy_ids': 'any', 'confirm_renewal': 'bool', 'payment_method': ['safepay', 'bank_transfer']})
    result = accept_order(ctx, org_id, ctx.params['order_id'], body['accepted_policy_ids'], body['confirm_renewal'], body['payment_method'])
    return {'order': order_detail(org_id, ctx.params['order_id']), 'invoice': to_dict(result['invoice']), 'checkout': result['checkout']}


# ---------- Billing (FR-06) ----------
def payment_json(p):
    return {'id': str(p.id), 'method': p.method, 'status': p.status, 'amount': p.amount, 'currency': p.currency, 'reference': p.reference,
            'gateway_ref': p.gateway_ref, 'bank_reference': p.bank_reference, 'paid_at': iso(p.paid_at), 'created_at': iso(p.created_at),
            'invoice_number': p.invoice.number}


@router.get('/api/portal/billing')
def billing(ctx):
    org_id = require_org(ctx, 'billing.view', allow_restricted=True).org_id
    return {
        'invoices': [to_dict(i) for i in Invoice.objects.filter(organization_id=org_id).order_by('-issued_at')],
        'payments': [payment_json(p) for p in Payment.objects.filter(organization_id=org_id).select_related('invoice').order_by('-created_at')],
        'cancellations': [to_dict(c) for c in Cancellation.objects.filter(organization_id=org_id).order_by('-submitted_at')],
    }


@router.get('/api/portal/invoices/<uuid:invoice_id>')
def invoice(ctx):
    org_id = require_org(ctx, 'billing.view', allow_restricted=True).org_id
    inv = Invoice.objects.select_related('order', 'subscription').filter(id=ctx.params['invoice_id'], organization_id=org_id).first() or fail(404, 'Invoice not found.')
    order = inv.order or (inv.subscription.order if inv.subscription else None)
    if inv.kind == 'renewal':
        lines = [{'kind': 'subscription', 'description': f'Renewal {iso(inv.period_start)[:10]} – {iso(inv.period_end)[:10]}', 'amount': inv.subtotal}]
    else:
        lines = [to_dict(line) for line in order.lines.all()] if order else []
    return {'invoice': to_dict(inv), 'organization': {'legal_name': Organization.objects.get(id=org_id).legal_name}, 'lines': lines,
            'payments': [payment_json(p) for p in inv.payments.select_related('invoice')]}


@router.post('/api/portal/invoices/<uuid:invoice_id>/pay')
def pay_invoice(ctx):
    org_id = require_org(ctx, 'billing.manage', allow_restricted=True).org_id
    method = validate(ctx.body, {'method': ['safepay', 'bank_transfer']})['method'] or 'safepay'
    inv = Invoice.objects.filter(id=ctx.params['invoice_id'], organization_id=org_id, status='open').first() or fail(404, 'No open invoice found.')
    payment = Payment.objects.filter(invoice=inv, status='pending', method=method).first() or create_payment(inv, method)
    return {'checkout': checkout_for(payment)}


@router.post('/api/portal/payments/<uuid:payment_id>/bank-reference')
def bank_reference(ctx):
    org_id = require_org(ctx, 'billing.manage', allow_restricted=True).org_id
    body = validate(ctx.body, {'bank_reference': 'string!', 'payer_name': 'string'})
    reject_card_data(body)
    p = Payment.objects.filter(id=ctx.params['payment_id'], organization_id=org_id, method='bank_transfer', status='pending').first() or fail(404, 'No pending bank transfer found.')
    p.status, p.bank_reference, p.payer_name = 'awaiting_reconciliation', body['bank_reference'], body['payer_name']
    p.save()
    audit(ctx, 'payment.bank_reference_submitted', org_id, 'payment', p.id)
    notify_staff('billing', f'Bank transfer to reconcile: {p.reference}', f"Bank reference {body['bank_reference']}.")


# ---------- Cancellation (FR-08, FR-09) ----------
@router.post('/api/portal/subscriptions/<uuid:subscription_id>/cancel')
def cancel(ctx):
    org_id = require_org(ctx, 'subscription.cancel', allow_restricted=True).org_id
    body = validate(ctx.body, {'reason': 'text'})
    reject_card_data(body)
    sub = Subscription.objects.select_related('product').filter(id=ctx.params['subscription_id'], organization_id=org_id).first() or fail(404, 'Subscription not found.')
    if sub.status not in ('active', 'past_due'):
        fail(409, 'This subscription is already cancelled.' if sub.status == 'cancel_scheduled' else 'This subscription is not active.')
    with transaction.atomic():
        c = Cancellation.objects.create(organization_id=org_id, subscription=sub, channel='portal', product_code=sub.product.code, account_email=ctx.user.email,
                                        reason=body['reason'], requested_by=ctx.user, acknowledged_at=now(), status='submitted')
        audit(ctx, 'cancellation.submitted', org_id, 'cancellation', c.id, {'channel': 'portal'})
        apply_cancellation_to_subscription(ctx, c, sub)
    c.refresh_from_db()
    return to_dict(c)


# ---------- Refunds (FR-10 – FR-16) ----------
@router.get('/api/portal/refunds')
def refunds(ctx):
    org_id = require_org(ctx, 'billing.view', allow_restricted=True).org_id
    return {'cases': [to_dict(c) for c in RefundCase.objects.filter(organization_id=org_id).order_by('-requested_at')], 'reasons': REFUND_REASONS}


@router.get('/api/portal/refunds/<uuid:case_id>')
def refund(ctx):
    org_id = require_org(ctx, 'billing.view', allow_restricted=True).org_id
    c = RefundCase.objects.filter(id=ctx.params['case_id'], organization_id=org_id).first() or fail(404, 'Refund case not found.')
    return to_dict(c, messages=[{'author_type': m.author_type, 'body': m.body, 'created_at': m.created_at} for m in c.messages.order_by('created_at')])


@router.post('/api/portal/refunds')
def request_refund(ctx):
    org_id = require_org(ctx, 'refunds.request', allow_restricted=True).org_id
    body = validate(ctx.body, {'payment_id': 'string!', 'reason_code': list(REFUND_REASONS), 'description': 'text!'})
    if not body['reason_code']:
        fail(422, 'Choose a reason.', {'reason_code': 'Required.'})
    reject_card_data({'description': body['description']})
    payment = (Payment.objects.select_related('invoice__order__product', 'invoice__subscription__product')
               .filter(id=body['payment_id'], organization_id=org_id, status__in=['paid', 'partially_refunded']).first()
               if _is_uuid(body['payment_id']) else None) or fail(404, 'Paid transaction not found.')
    if RefundCase.objects.filter(payment=payment).exclude(status__in=['declined', 'settled', 'failed']).exists():
        fail(409, 'There is already an open refund request for this payment.')
    inv = payment.invoice
    product = (inv.order.product if inv.order else inv.subscription.product if inv.subscription else None)
    case = open_refund_case(ctx, org_id, payment, kind_for(payment), body['reason_code'], body['description'], ctx.user.email,
                            product_code=product.code if product else None, created_by=ctx.user)
    return to_dict(case)


@router.post('/api/portal/refunds/<uuid:case_id>/reply')
def refund_reply(ctx):
    org_id = require_org(ctx, 'refunds.request', allow_restricted=True).org_id
    body = validate(ctx.body, {'message': 'text!'})
    reject_card_data(body)
    if not RefundCase.objects.filter(id=ctx.params['case_id'], organization_id=org_id).exists():
        fail(404, 'Refund case not found.')
    customer_reply(ctx, ctx.params['case_id'], body['message'])


# ---------- Customer records (FR-19, FR-20) ----------
@router.get('/api/portal/records')
def record_overview(ctx):
    access = require_org(ctx)
    school_reads = any(access.can(permission[0]) for permission in SCHOOL_RECORD_PERMISSIONS.values())
    if not access.can('records.read') and not school_reads:
        fail(403, 'Your role does not allow access to records.')
    org_id = access.org_id
    counts = {(r['product_code'], r['type']): r['n'] for r in Record.objects.filter(organization_id=org_id).values('product_code', 'type').annotate(n=Count('id'))}
    files = {r['product_code']: r['n'] for r in StoredFile.objects.filter(organization_id=org_id).values('product_code').annotate(n=Count('id'))}
    return [{'code': code, 'name': p['name'], 'access': has_access(org_id, code) and (code == 'digital_school' or access.can('records.read')), 'files': files.get(code, 0) if access.can('records.read') else 0,
             'types': [{'type': t, **d, 'count': counts.get((code, t), 0)} for t, d in p['records'].items()
                       if (access.can('records.read') if code != 'digital_school' or t not in SCHOOL_RECORD_PERMISSIONS else False)
                       or (code == 'digital_school' and t in SCHOOL_RECORD_PERMISSIONS and access.can(SCHOOL_RECORD_PERMISSIONS[t][0]))]} for code, p in PRODUCTS.items()]


@router.get('/api/portal/records/<str:product>/<str:record_type>')
def list_records(ctx):
    product, record_type = ctx.params['product'], ctx.params['record_type']
    org_id = require_record_access(ctx, product, record_type).org_id
    definition(product, record_type)
    if not has_access(org_id, product):
        fail(402, 'Your organization does not have an active subscription for this product. Owners can still export existing data from Data & privacy.')
    q = (ctx.query.get('q') or '').lower()
    rows = [record_json(r) for r in Record.objects.filter(organization_id=org_id, product_code=product, type=record_type).order_by('-created_at')]
    status = ctx.query.get('status')
    if product == 'digital_school' and record_type == 'student':
        if status == 'disabled':
            rows = [r for r in rows if r.get('status') in ('disabled', 'inactive', 'left', 'graduated')]
        elif status != 'all':
            rows = [r for r in rows if r.get('status', 'enrolled') == 'enrolled']
    elif product == 'digital_school' and record_type == 'fee' and status == 'defaulters':
        from django.utils import timezone
        today = timezone.localdate().isoformat()
        rows = [r for r in rows if r.get('status') in ('unpaid', 'partial') and r.get('due_on') and r['due_on'] < today]
    return [r for r in rows if not q or q in str(r).lower()]


@router.post('/api/portal/records/<str:product>/<str:record_type>')
def create_record(ctx):
    product, record_type = ctx.params['product'], ctx.params['record_type']
    org_id = require_record_access(ctx, product, record_type, write=True).org_id
    d = definition(product, record_type)
    if not has_access(org_id, product):
        fail(402, 'An active subscription is required to add records.')
    limit = record_limit(org_id, product)
    if limit and Record.objects.filter(organization_id=org_id, product_code=product).count() >= limit:
        fail(409, f'Your plan allows {limit} records for this product.')
    record = Record.objects.create(organization_id=org_id, product_code=product, type=record_type, data=clean_record(d, ctx.body), created_by=ctx.user)
    audit(ctx, 'record.created', org_id, f'{product}.{record_type}', record.id)
    return record_json(record)


@router.put('/api/portal/records/<str:product>/<str:record_type>/<uuid:record_id>')
def update_record(ctx):
    product, record_type = ctx.params['product'], ctx.params['record_type']
    org_id = require_record_access(ctx, product, record_type, write=True).org_id
    d = definition(product, record_type)
    if not has_access(org_id, product):
        fail(402, 'An active subscription is required to edit records.')
    record = Record.objects.filter(id=ctx.params['record_id'], organization_id=org_id, product_code=product, type=record_type).first() or fail(404, 'Record not found.')
    record.data, record.updated_at = clean_record(d, ctx.body), now()
    record.save()
    audit(ctx, 'record.updated', org_id, f'{product}.{record_type}', record.id)
    return record_json(record)


@router.delete('/api/portal/records/<str:product>/<str:record_type>/<uuid:record_id>')
def delete_record(ctx):
    product, record_type = ctx.params['product'], ctx.params['record_type']
    access = require_org(ctx)
    org_id = access.org_id
    if product == 'digital_school' and record_type in SCHOOL_RECORD_PERMISSIONS:
        if not access.can(SCHOOL_RECORD_PERMISSIONS[record_type][1]):
            fail(403, 'Your role does not allow this school record action.')
    elif not access.can('records.delete'):
        fail(403, 'Your role does not allow this record action.')
    deleted, _ = Record.objects.filter(id=ctx.params['record_id'], organization_id=org_id, product_code=product, type=record_type).delete()
    if not deleted:
        fail(404, 'Record not found.')
    audit(ctx, 'record.deleted', org_id, f'{product}.{record_type}', ctx.params['record_id'])


@router.get('/api/portal/files/<str:product>')
def list_files(ctx):
    org_id = require_org(ctx, 'records.read').org_id
    if not has_access(org_id, ctx.params['product']):
        fail(402, 'An active subscription is required.')
    return [{'id': str(f.id), 'name': f.name, 'mime': f.mime, 'size': f.size, 'created_at': iso(f.created_at)}
            for f in StoredFile.objects.filter(organization_id=org_id, product_code=ctx.params['product']).order_by('-created_at')]


@router.post('/api/portal/files/<str:product>')
def upload_file(ctx):
    org_id = require_org(ctx, 'records.write').org_id
    product = ctx.params['product']
    if product not in PRODUCTS:
        fail(404, 'Unknown product.')
    if not has_access(org_id, product):
        fail(402, 'An active subscription is required to upload files.')
    body = validate(ctx.body, {'name': 'string!', 'mime': 'string', 'base64': 'any'})
    try:
        content = base64.b64decode(str(body['base64'] or ''), validate=True)
    except (binascii.Error, ValueError):
        fail(422, 'The file could not be read.')
    if not content:
        fail(422, 'The file is empty.')
    if len(content) > 5 * 1024 * 1024:
        fail(413, 'Files must be 5 MB or smaller.')
    name = body['name'].replace('/', '_').replace('\\', '_')
    stored = StoredFile(organization_id=org_id, product_code=product, name=name, mime=body['mime'] or 'application/octet-stream', size=len(content), uploaded_by=ctx.user)
    stored.file.save(f'{org_id}/{stored.id}', ContentFile(content), save=False)
    stored.save()
    audit(ctx, 'file.uploaded', org_id, 'stored_file', stored.id, {'size': len(content)})
    return {'id': str(stored.id)}


@router.get('/api/portal/files/<str:product>/<uuid:file_id>')
def download_file(ctx):
    org_id = require_org(ctx, 'records.read').org_id
    f = StoredFile.objects.filter(id=ctx.params['file_id'], organization_id=org_id, product_code=ctx.params['product']).first() or fail(404, 'File not found.')
    audit(ctx, 'file.downloaded', org_id, 'stored_file', f.id)
    return FileResponse(f.file.open('rb'), as_attachment=True, filename=f.name, content_type=f.mime)


@router.delete('/api/portal/files/<str:product>/<uuid:file_id>')
def delete_file(ctx):
    org_id = require_org(ctx, 'records.delete').org_id
    f = StoredFile.objects.filter(id=ctx.params['file_id'], organization_id=org_id).first() or fail(404, 'File not found.')
    f.file.delete(save=False)
    f.delete()
    audit(ctx, 'file.deleted', org_id, 'stored_file', ctx.params['file_id'])


# ---------- Data export (FR-22), retention view, routed privacy requests (FR-21) ----------
# Export stays available after access ends so customers can retrieve their data (restricted accounts included).
def export_json(job):
    return {'id': str(job.id), 'status': job.status, 'created_at': iso(job.created_at), 'expires_at': iso(job.expires_at)}


@router.get('/api/portal/exports')
def exports(ctx):
    org_id = require_org(ctx, 'export.run', allow_restricted=True).org_id
    return [export_json(j) for j in ExportJob.objects.filter(organization_id=org_id).order_by('-created_at')]


@router.post('/api/portal/exports')
def create_export(ctx):
    return export_json(export_organization(ctx, require_org(ctx, 'export.run', allow_restricted=True).org_id))


@router.get('/api/portal/exports/<uuid:export_id>/download')
def download_export(ctx):
    org_id = require_org(ctx, 'export.run', allow_restricted=True).org_id
    job = ExportJob.objects.filter(id=ctx.params['export_id'], organization_id=org_id, status='ready', expires_at__gt=now()).first() or fail(404, 'Export not found or expired.')
    audit(ctx, 'data.export_downloaded', org_id, 'export_job', job.id)
    return FileResponse(job.file.open('rb'), as_attachment=True, filename=f'export-{job.created_at:%Y-%m-%d}.json', content_type='application/json')


@router.get('/api/portal/retention')
def retention(ctx):
    org_id = require_org(ctx, 'export.run', allow_restricted=True).org_id
    schedules = RetentionSchedule.objects.filter(organization_id__isnull=True) | RetentionSchedule.objects.filter(organization_id=org_id)
    return [{'product_code': s.product_code, 'record_class': s.record_class, 'retain_days': s.retain_days, 'action': s.action,
             'after_event': s.after_event, 'confirmed': s.confirmed} for s in schedules.order_by('product_code', 'record_class')]


@router.get('/api/portal/privacy-requests')
def routed_privacy(ctx):
    org_id = require_org(ctx, 'privacy.manage', allow_restricted=True).org_id
    return [to_dict(p, exclude=('otp_hash', 'otp_expires_at')) for p in PrivacyRequest.objects.filter(routed_organization_id=org_id).order_by('-routed_at')]


@router.post('/api/portal/privacy-requests/<uuid:request_id>/respond')
def respond_privacy(ctx):
    org_id = require_org(ctx, 'privacy.manage', allow_restricted=True).org_id
    body = validate(ctx.body, {'response': 'text!'})
    pr = PrivacyRequest.objects.filter(id=ctx.params['request_id'], routed_organization_id=org_id).first() or fail(404, 'Request not found.')
    pr.customer_response, pr.status = body['response'], 'customer_responded'
    pr.save()
    audit(ctx, 'privacy.customer_responded', org_id, 'privacy_request', pr.id)
    notify_staff('support', f'Customer responded to {pr.number}', 'Review and close the privacy request.')


# ---------- Support, incidents, feedback (FR-24, FR-30) ----------
@router.get('/api/portal/tickets')
def tickets(ctx):
    org_id = require_org(ctx, 'tickets.create', allow_restricted=True).org_id
    return [to_dict(t) for t in Ticket.objects.filter(organization_id=org_id).order_by('-updated_at')]


@router.post('/api/portal/tickets')
def create_ticket(ctx):
    org_id = require_org(ctx, 'tickets.create', allow_restricted=True).org_id
    body = validate(ctx.body, {'kind': TICKET_KINDS, 'severity': ['low', 'normal', 'high', 'urgent'], 'subject': 'string!', 'body': 'text!'})
    reject_card_data({'subject': body['subject'], 'body': body['body']})
    with transaction.atomic():
        t = Ticket.objects.create(number=next_number('ticket', 'T'), organization_id=org_id, created_by=ctx.user, contact_email=ctx.user.email,
                                  kind=body['kind'] or 'support', severity=body['severity'] or 'normal', subject=body['subject'])
        TicketMessage.objects.create(ticket=t, author_type='customer', author=ctx.user, body=body['body'])
        audit(ctx, 'ticket.created', org_id, 'ticket', t.id, {'kind': t.kind, 'severity': t.severity})
    notify_staff('security' if t.kind in ('security', 'incident') else 'support', f'{t.number}: {t.subject}', f'{t.kind} / {t.severity}')
    send_email(ctx.user.email, f'We received {t.number}', f'Thanks — we logged your request "{t.subject}". Please don\'t send passwords or full card details.',
               organization=org_id)
    return to_dict(t)


@router.get('/api/portal/tickets/<uuid:ticket_id>')
def ticket(ctx):
    org_id = require_org(ctx, 'tickets.create', allow_restricted=True).org_id
    t = Ticket.objects.filter(id=ctx.params['ticket_id'], organization_id=org_id).first() or fail(404, 'Ticket not found.')
    return to_dict(t, messages=[{'author_type': m.author_type, 'body': m.body, 'created_at': m.created_at}
                                for m in t.messages.filter(internal=False).order_by('created_at')])


@router.post('/api/portal/tickets/<uuid:ticket_id>/messages')
def ticket_message(ctx):
    org_id = require_org(ctx, 'tickets.create', allow_restricted=True).org_id
    body = validate(ctx.body, {'body': 'text!'})
    reject_card_data(body)
    t = Ticket.objects.filter(id=ctx.params['ticket_id'], organization_id=org_id).first() or fail(404, 'Ticket not found.')
    TicketMessage.objects.create(ticket=t, author_type='customer', author=ctx.user, body=body['body'])
    t.updated_at = now()
    if t.status == 'waiting_on_customer':
        t.status = 'open'
    t.save()


@router.post('/api/portal/feedback')
def feedback(ctx):
    org_id = require_org(ctx, allow_restricted=True).org_id
    body = validate(ctx.body, {'category': ['idea', 'usability', 'bug', 'other'], 'body': 'text!'})
    reject_card_data(body)
    Feedback.objects.create(organization_id=org_id, user=ctx.user, category=body['category'] or 'idea', body=body['body'])


# ---------- Integrations and AI disclosure (FR-27, FR-28) ----------
@router.get('/api/portal/integrations')
def org_integrations(ctx):
    org_id = require_org(ctx, allow_restricted=True).org_id
    state = {oi.integration_id: oi for oi in OrgIntegration.objects.filter(organization_id=org_id)}
    out = []
    for i in Integration.objects.order_by('category', 'name'):
        oi = state.get(i.id)
        notice = current_policy(i.notice_policy_type) if i.notice_policy_type else None
        out.append(to_dict(i, enabled=bool(oi and oi.enabled), updated_at=oi.updated_at if oi else None,
                           notice={'id': str(notice.id), 'version': notice.version, 'title': notice.title, 'body': notice.body} if notice else None))
    return out


@router.post('/api/portal/integrations/<str:code>')
def toggle_integration(ctx):
    org_id = require_org(ctx, 'integrations.manage').org_id
    body = validate(ctx.body, {'enabled': 'bool', 'accepted_notice_id': 'string'})
    integration = Integration.objects.filter(code=ctx.params['code']).first() or fail(404, 'Integration not found.')
    if integration.category in ('payment', 'bank'):
        fail(409, 'Payment methods are chosen at checkout.')
    acceptance = None
    if body['enabled'] and integration.notice_policy_type:
        notice = current_policy(integration.notice_policy_type)
        if not notice or body['accepted_notice_id'] != str(notice.id):
            fail(422, f"Please read and accept the {notice.title if notice else 'feature notice'} before enabling this feature.")
        acceptance = Acceptance.objects.create(organization_id=org_id, user=ctx.user, policy_document=notice, ip=ctx.ip, user_agent=ctx.user_agent)
    oi, _ = OrgIntegration.objects.get_or_create(organization_id=org_id, integration=integration, defaults={'enabled': False})
    oi.enabled, oi.changed_by, oi.updated_at = body['enabled'], ctx.user, now()
    if acceptance:
        oi.acceptance = acceptance
    oi.save()
    audit(ctx, 'integration.enabled' if body['enabled'] else 'integration.disabled', org_id, 'integration', integration.code)


# ---------- Updated policies (FR-29) ----------
@router.post('/api/portal/policies/accept')
def accept_policies(ctx):
    org_id = require_org(ctx, 'org.manage', allow_restricted=True).org_id
    ids = {str(i) for i in (validate(ctx.body, {'policy_ids': 'any'})['policy_ids'] or [])}
    for p in pending_policies(org_id):
        if p['id'] in ids:
            Acceptance.objects.create(organization_id=org_id, user=ctx.user, policy_document_id=p['id'], ip=ctx.ip, user_agent=ctx.user_agent)
            audit(ctx, 'policy.accepted', org_id, 'policy_document', p['id'], {'type': p['type'], 'version': p['version']})
    return {'pending': pending_policies(org_id)}
