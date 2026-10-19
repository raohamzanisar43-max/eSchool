"""Novu Labs staff console endpoints (least privilege; customer content only via time-boxed grants)."""
import datetime as dt
import uuid

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q

from ..api import fail, iso, now, to_dict, validate
from ..audit import audit, verify_chain
from ..models import (AuditEvent, Cancellation, DeletionRun, Feedback, Holiday, Integration, LegalHold, Membership, Order, OrderLine, OrgContact,
                      OrgIntegration, Organization, Payment, PolicyDocument, PolicyNotice, PrivacyRequest, Product, Record, RefundCase,
                      RetentionSchedule, StaffAccessGrant, Subscription, Ticket, TicketMessage, User, Invoice)
from ..notify import org_emails, send_email
from ..permissions import STAFF_PERMISSIONS, active_grant, require_staff
from ..products import PRODUCTS, PROTECTED_CLASSES, record_classes
from ..services import refunds as refund_service
from ..services.billing import ACCESS_STATUSES, activate_order, apply_cancellation_to_subscription, mark_payment_paid, next_number, run_renewals, tax_on
from ..services.data import run_retention
from ..urls_registry import router
from .public import password_errors
from .portal import payment_json

SEVERITY_ORDER = {'urgent': 0, 'high': 1, 'normal': 2, 'low': 3}


def _uuid_or_none(value):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        return None


@router.get('/api/console/overview')
def overview(ctx):
    require_staff(ctx, 'console.view')
    at = now()
    open_tickets = Ticket.objects.exclude(status__in=['resolved', 'closed'])
    return {
        'refunds_open': RefundCase.objects.filter(status__in=['submitted', 'under_review', 'info_requested']).count(),
        'refunds_response_overdue': RefundCase.objects.filter(status__in=['submitted', 'under_review'], response_due__lt=at).count(),
        'refunds_initiation_overdue': RefundCase.objects.filter(status='approved', initiation_due__lt=at).count(),
        'cancellations_pending': Cancellation.objects.filter(status='submitted').count(),
        'payments_to_reconcile': Payment.objects.filter(status='awaiting_reconciliation').count(),
        'privacy_open': PrivacyRequest.objects.exclude(status__in=['closed', 'awaiting_verification']).count(),
        'tickets_open': open_tickets.count(),
        'security_open': open_tickets.filter(kind__in=['security', 'incident']).count(),
        'orgs_restricted': Organization.objects.filter(status='restricted').count(),
        'active_subscriptions': Subscription.objects.filter(status__in=ACCESS_STATUSES).count(),
        'unconfirmed_retention': RetentionSchedule.objects.filter(confirmed=False).count(),
        'payment_mode': settings.NOVU['PAYMENTS']['MODE'],
    }


# ---------- Organizations ----------
@router.get('/api/console/orgs')
def orgs(ctx):
    require_staff(ctx, 'orgs.view')
    q = (ctx.query.get('q') or '').strip()
    qs = Organization.objects.all()
    if q:
        qs = qs.filter(Q(legal_name__icontains=q) | Q(memberships__user__email__icontains=q)).distinct()
    out = []
    for o in qs.order_by('-created_at')[:100]:
        subs = Subscription.objects.filter(organization=o).select_related('product')
        out.append(to_dict(o, subscriptions=', '.join(f'{s.product.name}:{s.status}' for s in subs) or None))
    return out


@router.get('/api/console/orgs/<uuid:org_id>')
def org_detail(ctx):
    require_staff(ctx, 'orgs.view')
    org_id = ctx.params['org_id']
    org = Organization.objects.filter(id=org_id).first() or fail(404, 'Organization not found.')
    grant = active_grant(ctx.user, org_id)
    return {
        'organization': to_dict(org),
        'contacts': [{'kind': c.kind, 'name': c.name, 'email': c.email, 'phone': c.phone} for c in OrgContact.objects.filter(organization=org)],
        'members': [{'name': m.user.name, 'email': m.user.email, 'role_name': m.role.name, 'status': m.status}
                    for m in Membership.objects.filter(organization=org).select_related('user', 'role')],
        'subscriptions': [to_dict(s, product_name=s.product.name) for s in Subscription.objects.filter(organization=org).select_related('product').order_by('-activated_at')],
        'orders': [to_dict(o, product_name=o.product.name, lines=[to_dict(line) for line in o.lines.all()])
                   for o in Order.objects.filter(organization=org).select_related('product').order_by('-created_at')],
        'invoices': [to_dict(i) for i in Invoice.objects.filter(organization=org).order_by('-issued_at')],
        'grants': [to_dict(g, staff_name=g.staff_user.name) for g in StaffAccessGrant.objects.filter(organization=org).select_related('staff_user').order_by('-created_at')[:20]],
        'holds': [to_dict(h) for h in LegalHold.objects.filter(organization=org).order_by('-created_at')],
        'my_grant': to_dict(grant) if grant else None,
        'record_counts': list(Record.objects.filter(organization=org).values('product_code', 'type').annotate(n=Count('id'))),
        'products': {code: {'name': p['name'], 'types': list(p['records'])} for code, p in PRODUCTS.items()},
    }


@router.post('/api/console/orgs/<uuid:org_id>/restrict')
def restrict(ctx):
    """FR-26: restrict abusive accounts with a recorded reason and notice where practicable."""
    require_staff(ctx, 'abuse.manage')
    body = validate(ctx.body, {'level': ['read_only', 'blocked'], 'reason': 'text!', 'notify': 'bool', 'notice_withheld_reason': 'text'})
    if not body['level']:
        fail(422, 'Choose a restriction level.')
    if not body['notify'] and not body['notice_withheld_reason']:
        fail(422, 'Explain why notice is not practicable, or send a notice.', {'notice_withheld_reason': 'Required when not notifying.'})
    org = Organization.objects.filter(id=ctx.params['org_id']).first() or fail(404, 'Organization not found.')
    org.status, org.restriction_level, org.restricted_reason = 'restricted', body['level'], body['reason']
    org.save()
    audit(ctx, 'org.restricted', org.id, 'organization', org.id, body)
    if body['notify']:
        for to in org_emails(org.id, 'org.manage'):
            send_email(to, 'Your account has been restricted',
                       f"Access to {org.legal_name} has been {'suspended' if body['level'] == 'blocked' else 'limited to read-only'}.\n\nReason: {body['reason']}\n\n"
                       'You can still contact support and export your data. Reply through support if you believe this is a mistake.', organization=org.id)


@router.post('/api/console/orgs/<uuid:org_id>/unrestrict')
def unrestrict(ctx):
    require_staff(ctx, 'abuse.manage')
    body = validate(ctx.body, {'reason': 'text!'})
    org_id = ctx.params['org_id']
    Organization.objects.filter(id=org_id).update(status='active', restriction_level=None, restricted_reason=None)
    audit(ctx, 'org.unrestricted', org_id, 'organization', org_id, body)
    for to in org_emails(org_id, 'org.manage'):
        send_email(to, 'Your account restriction has been lifted', 'Full access has been restored.', organization=org_id)


@router.post('/api/console/orgs/<uuid:org_id>/revoke-sessions')
def revoke_sessions(ctx):
    require_staff(ctx, 'sessions.revoke')
    body = validate(ctx.body, {'reason': 'text!'})
    org_id = ctx.params['org_id']
    revoked = User.objects.filter(memberships__organization_id=org_id).distinct().update(sessions_revoked_at=now())
    audit(ctx, 'security.sessions_revoked', org_id, 'organization', org_id, {**body, 'users': revoked})
    return {'revoked': revoked}


# ---------- Time-boxed staff access to customer content (NFR-02) ----------
@router.post('/api/console/orgs/<uuid:org_id>/grants')
def create_grant(ctx):
    require_staff(ctx, 'grants.request')
    body = validate(ctx.body, {'reason': 'text!', 'ticket_number': 'string', 'hours': 'int'})
    org_id = ctx.params['org_id']
    ticket = Ticket.objects.filter(number=body['ticket_number'], organization_id=org_id).first() if body['ticket_number'] else None
    if body['ticket_number'] and not ticket:
        fail(422, 'That ticket does not belong to this organization.', {'ticket_number': 'Not found for this organization.'})
    hours = min(body['hours'] or 2, settings.NOVU['STAFF_GRANT_MAX_HOURS'])
    grant = StaffAccessGrant.objects.create(staff_user=ctx.user, organization_id=org_id, ticket=ticket, reason=body['reason'], expires_at=now() + dt.timedelta(hours=hours))
    audit(ctx, 'staff.grant_created', org_id, 'staff_access_grant', grant.id, {'reason': body['reason'], 'hours': hours, 'ticket': body['ticket_number']})
    return to_dict(grant)


@router.post('/api/console/grants/<uuid:grant_id>/revoke')
def revoke_grant(ctx):
    require_staff(ctx, 'console.view')
    grant = StaffAccessGrant.objects.filter(id=ctx.params['grant_id']).first() or fail(404, 'Grant not found.')
    grant.revoked_at = now()
    grant.save()
    audit(ctx, 'staff.grant_revoked', grant.organization_id, 'staff_access_grant', grant.id)


@router.get('/api/console/orgs/<uuid:org_id>/records/<str:product>/<str:record_type>')
def granted_records(ctx):
    require_staff(ctx, 'console.view')
    org_id, product, record_type = ctx.params['org_id'], ctx.params['product'], ctx.params['record_type']
    grant = active_grant(ctx.user, org_id)
    if not grant:
        fail(403, 'Customer content requires an active, time-boxed access grant with a reason.')
    if record_type not in PRODUCTS.get(product, {}).get('records', {}):
        fail(404, 'Unknown record type.')
    audit(ctx, 'staff.content_read', org_id, f'{product}.{record_type}', context={'grant': grant.id})
    return [{'id': str(r.id), **r.data, 'updated_at': iso(r.updated_at)}
            for r in Record.objects.filter(organization_id=org_id, product_code=product, type=record_type).order_by('-created_at')[:200]]


# ---------- Staff-built orders and special services (FR-01, FR-16) ----------
@router.post('/api/console/orgs/<uuid:org_id>/orders')
def staff_order(ctx):
    require_staff(ctx, 'orders.manage')
    body = validate(ctx.body, {
        'product_code': list(PRODUCTS), 'term_months': 'int!', 'currency': 'string', 'tax_rate_bp': 'int', 'seats': 'int', 'record_limit': 'int',
        'auto_renew': 'bool', 'renewal_period_months': 'int', 'renewal_amount': 'int', 'support_commitment': 'text', 'contract_ref': 'string',
        'supersedes_public_terms': 'bool', 'liability_terms': 'text', 'sla_schedule_ref': 'string', 'lines': 'any'})
    if not body['product_code']:
        fail(422, 'Choose a product.')
    lines = [line for line in (body['lines'] or []) if isinstance(line, dict) and line.get('description') and isinstance(line.get('amount'), int) and line['amount'] >= 0]
    if not lines:
        fail(422, 'Add at least one order line.')
    if any(line.get('kind') not in OrderLine.KINDS for line in lines):
        fail(422, 'Unknown line type.')
    if body['auto_renew'] and not (body['renewal_period_months'] and body['renewal_amount']):
        fail(422, 'Automatic renewal needs a renewal period and amount to disclose.')
    org = Organization.objects.filter(id=ctx.params['org_id']).first() or fail(404, 'Organization not found.')
    subtotal = sum(line['amount'] for line in lines)
    tax = tax_on(subtotal, body['tax_rate_bp'] or 0)
    with transaction.atomic():
        order = Order.objects.create(
            organization=org, product=Product.objects.get(code=body['product_code']), source='staff', seats=body['seats'], term_months=body['term_months'],
            currency=body['currency'] or 'PKR', subtotal=subtotal, tax=tax, total=subtotal + tax, tax_rate_bp=body['tax_rate_bp'] or 0,
            auto_renew=body['auto_renew'], renewal_period_months=body['renewal_period_months'] if body['auto_renew'] else None,
            renewal_amount=body['renewal_amount'] if body['auto_renew'] else None, support_commitment=body['support_commitment'],
            limits={'users': body['seats'], 'records': body['record_limit']}, contract_ref=body['contract_ref'],
            supersedes_public_terms=body['supersedes_public_terms'], governing_law=settings.NOVU['OPERATOR']['governingLaw'],
            liability_terms=body['liability_terms'], sla_schedule_ref=body['sla_schedule_ref'], status='pending_acceptance', created_by=ctx.user)
        for line in lines:
            OrderLine.objects.create(order=order, kind=line['kind'], description=str(line['description'])[:300], amount=line['amount'])
        audit(ctx, 'order.created', org.id, 'order', order.id, {'source': 'staff', 'total': order.total})
    for to in org_emails(org.id, 'billing.manage'):
        send_email(to, 'A new order is ready for your review', 'Review the order terms, pricing and renewal details in Billing, then accept to proceed.', organization=org.id)
    return to_dict(order)


@router.patch('/api/console/order-lines/<uuid:line_id>')
def line_delivery(ctx):
    require_staff(ctx, 'orders.manage')
    body = validate(ctx.body, {'delivery_status': ['not_started', 'in_progress', 'delivered']})
    line = OrderLine.objects.select_related('order').filter(id=ctx.params['line_id']).first() or fail(404, 'Line not found.')
    line.delivery_status = body['delivery_status'] or line.delivery_status
    line.save()
    audit(ctx, 'order.line_delivery', line.order.organization_id, 'order_line', line.id, body)


@router.post('/api/console/orders/<uuid:order_id>/approve-arrangement')
def approve_arrangement(ctx):
    require_staff(ctx, 'orders.manage')
    body = validate(ctx.body, {'note': 'text!'})
    order = Order.objects.filter(id=ctx.params['order_id'], status='pending_payment').first() or fail(409, 'Only accepted orders awaiting payment can be activated on an approved arrangement.')
    with transaction.atomic():
        audit(ctx, 'order.arrangement_approved', order.organization_id, 'order', order.id, body)
        activate_order(ctx, order, f"approved_arrangement: {body['note']}")


# ---------- Payments ----------
@router.get('/api/console/payments')
def payments(ctx):
    require_staff(ctx, 'payments.manage')
    qs = Payment.objects.select_related('invoice', 'organization').order_by('-created_at')
    if ctx.query.get('status'):
        qs = qs.filter(status=ctx.query['status'])
    return [{**payment_json(p), 'invoice_kind': p.invoice.kind, 'legal_name': p.organization.legal_name} for p in qs[:200]]


@router.post('/api/console/payments/<uuid:payment_id>/reconcile')
def reconcile(ctx):
    require_staff(ctx, 'payments.manage')
    body = validate(ctx.body, {'bank_reference': 'string!'})
    return to_dict(mark_payment_paid(ctx, ctx.params['payment_id'], bank_reference=body['bank_reference'], reconciled_by=ctx.user))


@router.post('/api/console/payments/<uuid:payment_id>/reject')
def reject_payment(ctx):
    require_staff(ctx, 'payments.manage')
    body = validate(ctx.body, {'note': 'text!'})
    p = Payment.objects.filter(id=ctx.params['payment_id'], status='awaiting_reconciliation').first() or fail(404, 'No payment awaiting reconciliation.')
    p.status, p.bank_reference = 'pending', None
    p.save()
    audit(ctx, 'payment.reconciliation_rejected', p.organization_id, 'payment', p.id, body)
    for to in org_emails(p.organization_id, 'billing.manage'):
        send_email(to, f'We could not match payment {p.reference}', f"{body['note']}\n\nPlease check the bank reference and submit it again from Billing.", organization=p.organization_id)


# ---------- Cancellations ----------
@router.get('/api/console/cancellations')
def cancellations(ctx):
    require_staff(ctx, 'cancellations.manage')
    rows = Cancellation.objects.select_related('organization', 'subscription').order_by('-submitted_at')[:200]
    out = [to_dict(c, legal_name=c.organization.legal_name if c.organization else None,
                   current_period_end=c.subscription.current_period_end if c.subscription else None,
                   subscription_status=c.subscription.status if c.subscription else None) for c in rows]
    return sorted(out, key=lambda c: c['status'] != 'submitted')


@router.post('/api/console/cancellations/<uuid:cancellation_id>/confirm')
def confirm_cancellation(ctx):
    require_staff(ctx, 'cancellations.manage')
    body = validate(ctx.body, {'subscription_id': 'string', 'effective_date': 'date', 'note': 'text'})
    c = Cancellation.objects.filter(id=ctx.params['cancellation_id'], status='submitted').first() or fail(409, 'Cancellation already processed.')
    sub_id = _uuid_or_none(body['subscription_id']) or c.subscription_id
    sub = Subscription.objects.filter(id=sub_id).first() if sub_id else None
    if not sub:
        fail(422, 'Link the cancellation to a subscription first.', {'subscription_id': 'Required.'})
    if sub.status not in ('active', 'past_due'):
        fail(409, f'Subscription is {sub.status}.')
    effective = None
    if body['effective_date']:
        from django.utils import timezone
        effective = timezone.make_aware(dt.datetime.combine(body['effective_date'], dt.time()))
    with transaction.atomic():
        c.staff_note = body['note']
        apply_cancellation_to_subscription(ctx, c, sub, effective)


@router.post('/api/console/cancellations/<uuid:cancellation_id>/reject')
def reject_cancellation(ctx):
    require_staff(ctx, 'cancellations.manage')
    body = validate(ctx.body, {'note': 'text!'})
    c = Cancellation.objects.filter(id=ctx.params['cancellation_id'], status='submitted').first() or fail(409, 'Cancellation already processed.')
    c.status, c.staff_note, c.processed_by, c.processed_at = 'unverified', body['note'], ctx.user, now()
    c.save()
    audit(ctx, 'cancellation.unverified', c.organization_id, 'cancellation', c.id, body)
    send_email(c.account_email, 'We need more information to process your cancellation',
               f"{body['note']}\n\nPlease reply with the organization, product, account email and invoice or transaction reference.")


# ---------- Refunds ----------
@router.get('/api/console/refunds')
def refunds(ctx):
    require_staff(ctx, 'refunds.manage')
    cases = [to_dict(c, legal_name=c.organization.legal_name if c.organization else None)
             for c in RefundCase.objects.select_related('organization').order_by('-requested_at')[:200]]
    cases.sort(key=lambda c: c['status'] not in ('submitted', 'under_review', 'approved'))
    return {'cases': cases, 'reasons': refund_service.REFUND_REASONS, 'decline_bases': refund_service.DECLINE_BASES, 'now': iso(now())}


@router.get('/api/console/refunds/<uuid:case_id>')
def refund_case(ctx):
    require_staff(ctx, 'refunds.manage')
    c = RefundCase.objects.select_related('organization', 'payment__invoice').filter(id=ctx.params['case_id']).first() or fail(404, 'Refund case not found.')
    return to_dict(c, legal_name=c.organization.legal_name if c.organization else None,
                   messages=[{'author_type': m.author_type, 'body': m.body, 'created_at': m.created_at} for m in c.messages.order_by('created_at')],
                   payment={**payment_json(c.payment), 'invoice_kind': c.payment.invoice.kind} if c.payment else None,
                   proposal=refund_service.propose(c), reasons=refund_service.REFUND_REASONS, decline_bases=refund_service.DECLINE_BASES)


@router.post('/api/console/refunds/<uuid:case_id>/link-payment')
def link_payment(ctx):
    require_staff(ctx, 'refunds.manage')
    body = validate(ctx.body, {'reference': 'string!'})
    payment = refund_service.find_payment_by_ref(body['reference']) or fail(404, 'No payment matches that reference.')
    RefundCase.objects.filter(id=ctx.params['case_id']).update(payment=payment, organization_id=payment.organization_id)
    audit(ctx, 'refund.payment_linked', payment.organization_id, 'refund_case', ctx.params['case_id'])


@router.post('/api/console/refunds/<uuid:case_id>/request-info')
def refund_request_info(ctx):
    require_staff(ctx, 'refunds.manage')
    refund_service.request_info(ctx, ctx.params['case_id'], validate(ctx.body, {'message': 'text!'})['message'])


@router.post('/api/console/refunds/<uuid:case_id>/decide')
def refund_decide(ctx):
    require_staff(ctx, 'refunds.manage')
    body = validate(ctx.body, {'decision': ['approved', 'partially_approved', 'declined'], 'basis': 'string!', 'rationale': 'text!', 'amount': 'int',
                               'terminate_subscription': 'bool', 'statutory_rights_checked': 'bool'})
    if not body['decision']:
        fail(422, 'Choose a decision.')
    refund_service.decide(ctx, ctx.params['case_id'], **body)


@router.post('/api/console/refunds/<uuid:case_id>/initiate')
def refund_initiate(ctx):
    require_staff(ctx, 'refunds.manage')
    body = validate(ctx.body, {'method': ['original', 'verified_alternative'], 'provider_ref': 'string!'})
    if not body['method']:
        fail(422, 'Choose the refund method.')
    refund_service.initiate(ctx, ctx.params['case_id'], body['method'], body['provider_ref'])


@router.post('/api/console/refunds/<uuid:case_id>/settle')
def refund_settle(ctx):
    require_staff(ctx, 'refunds.manage')
    outcome = validate(ctx.body, {'outcome': ['settled', 'failed']})['outcome'] or fail(422, 'Choose the outcome.')
    refund_service.settle(ctx, ctx.params['case_id'], outcome)


@router.post('/api/console/refunds')
def staff_refund(ctx):
    require_staff(ctx, 'refunds.manage')
    body = validate(ctx.body, {'transaction_ref': 'string!', 'reason_code': list(refund_service.REFUND_REASONS), 'description': 'text!', 'account_email': 'email!'})
    payment = refund_service.find_payment_by_ref(body['transaction_ref']) or fail(404, 'No payment matches that reference.')
    case = refund_service.open_refund_case(ctx, payment.organization_id, payment, refund_service.kind_for(payment), body['reason_code'] or 'other',
                                           body['description'], body['account_email'], created_by=ctx.user)
    return to_dict(case)


# ---------- Privacy requests (FR-21) ----------
@router.get('/api/console/privacy')
def privacy(ctx):
    require_staff(ctx, 'privacy.manage')
    rows = PrivacyRequest.objects.select_related('routed_organization').order_by('-created_at')[:200]
    out = [to_dict(p, exclude=('otp_hash',), routed_to=p.routed_organization.legal_name if p.routed_organization else None) for p in rows]
    return sorted(out, key=lambda p: p['status'] == 'closed')


@router.post('/api/console/privacy/<uuid:request_id>/controller')
def privacy_controller(ctx):
    require_staff(ctx, 'privacy.manage')
    body = validate(ctx.body, {'controller': ['novu_labs', 'customer', 'mixed'], 'organization_id': 'string', 'note': 'text'})
    if not body['controller']:
        fail(422, 'Choose who controls the records.')
    pr = PrivacyRequest.objects.filter(id=ctx.params['request_id'], verification_status='verified').first() or fail(409, 'Only verified requests can be routed.')
    route_to = None
    if body['controller'] in ('customer', 'mixed'):
        org_id = _uuid_or_none(body['organization_id'])
        route_to = (Organization.objects.filter(id=org_id).first() if org_id else None) or fail(422, 'Choose the organization that controls the records.', {'organization_id': 'Required.'})
    pr.controller, pr.routed_organization, pr.routed_at = body['controller'], route_to, now() if route_to else None
    pr.status, pr.handled_by = 'routed_to_customer' if route_to else 'in_progress', ctx.user
    pr.save()
    audit(ctx, 'privacy.controller_set', route_to.id if route_to else None, 'privacy_request', pr.id, {'controller': body['controller']})
    if route_to:
        recipients = sorted(set(OrgContact.objects.filter(organization=route_to, kind='privacy').values_list('email', flat=True)) | set(org_emails(route_to.id, 'privacy.manage')))
        for to in recipients:
            send_email(to, f'Privacy request {pr.number} for your organization',
                       f'A verified {pr.type} request from {pr.requester_name} ({pr.requester_email}) concerns records your organization controls. '
                       'Please review it in Data & privacy and respond.', organization=route_to.id)
        send_email(pr.requester_email, f'Update on privacy request {pr.number}',
                   f'The records you asked about are controlled by {route_to.legal_name}, which uses our service. We have passed your request to them and will help where appropriate.'
                   + (' We will separately respond about information Novu Labs controls.' if body['controller'] == 'mixed' else ''))


@router.post('/api/console/privacy/<uuid:request_id>/close')
def privacy_close(ctx):
    require_staff(ctx, 'privacy.manage')
    body = validate(ctx.body, {'outcome': ['completed', 'partially_completed', 'refused'], 'response_summary': 'text!'})
    if not body['outcome']:
        fail(422, 'Choose the outcome.')
    pr = PrivacyRequest.objects.filter(id=ctx.params['request_id']).exclude(status='closed').first() or fail(409, 'Request already closed.')
    pr.status, pr.response_summary, pr.closed_at, pr.handled_by = 'closed', f"[{body['outcome']}] {body['response_summary']}", now(), ctx.user
    pr.save()
    audit(ctx, 'privacy.closed', pr.routed_organization_id, 'privacy_request', pr.id, {'outcome': body['outcome']})
    send_email(pr.requester_email, f'Response to privacy request {pr.number}',
               f"{body['response_summary']}\n\nSome information may be kept where the law requires it (for example tax and billing records) or while backups rotate.")


# ---------- Tickets and incidents (FR-24) ----------
@router.get('/api/console/tickets')
def tickets(ctx):
    require_staff(ctx, 'tickets.manage')
    qs = Ticket.objects.select_related('organization')
    if ctx.query.get('kind'):
        qs = qs.filter(kind=ctx.query['kind'])
    rows = [to_dict(t, legal_name=t.organization.legal_name if t.organization else None) for t in qs.order_by('-updated_at')[:200]]
    return sorted(rows, key=lambda t: (t['status'] in ('resolved', 'closed'), SEVERITY_ORDER.get(t['severity'], 9)))


@router.post('/api/console/tickets')
def staff_ticket(ctx):
    require_staff(ctx, 'tickets.manage')
    body = validate(ctx.body, {'organization_id': 'string', 'kind': ['support', 'service_fault', 'security', 'incident', 'billing', 'abuse_report'],
                               'severity': ['low', 'normal', 'high', 'urgent'], 'subject': 'string!', 'body': 'text!'})
    org_id = _uuid_or_none(body['organization_id'])
    if body['organization_id'] and not (org_id and Organization.objects.filter(id=org_id).exists()):
        fail(422, 'Organization not found.', {'organization_id': 'Not found.'})
    with transaction.atomic():
        t = Ticket.objects.create(number=next_number('ticket', 'T'), organization_id=org_id, created_by=ctx.user, kind=body['kind'] or 'incident',
                                  severity=body['severity'] or 'normal', subject=body['subject'])
        TicketMessage.objects.create(ticket=t, author_type='staff', author=ctx.user, body=body['body'], internal=True)
        audit(ctx, 'ticket.created', org_id, 'ticket', t.id, {'kind': t.kind, 'severity': t.severity, 'detected_by': 'staff'})
    return to_dict(t)


@router.get('/api/console/tickets/<uuid:ticket_id>')
def ticket(ctx):
    require_staff(ctx, 'tickets.manage')
    t = Ticket.objects.select_related('organization').filter(id=ctx.params['ticket_id']).first() or fail(404, 'Ticket not found.')
    return to_dict(t, legal_name=t.organization.legal_name if t.organization else None,
                   messages=[to_dict(m, author_name=m.author.name if m.author else None) for m in t.messages.select_related('author').order_by('created_at')])


@router.patch('/api/console/tickets/<uuid:ticket_id>')
def update_ticket(ctx):
    require_staff(ctx, 'tickets.manage')
    body = validate(ctx.body, {'status': ['open', 'triaged', 'investigating', 'waiting_on_customer', 'resolved', 'closed'], 'severity': ['low', 'normal', 'high', 'urgent']})
    t = Ticket.objects.filter(id=ctx.params['ticket_id']).first() or fail(404, 'Ticket not found.')
    fields = {k: v for k, v in body.items() if v}
    for k, v in fields.items():
        setattr(t, k, v)
    t.assignee, t.updated_at = ctx.user, now()
    t.save()
    audit(ctx, 'ticket.updated', t.organization_id, 'ticket', t.id, fields)


@router.post('/api/console/tickets/<uuid:ticket_id>/messages')
def ticket_message(ctx):
    require_staff(ctx, 'tickets.manage')
    body = validate(ctx.body, {'body': 'text!', 'internal': 'bool'})
    t = Ticket.objects.filter(id=ctx.params['ticket_id']).first() or fail(404, 'Ticket not found.')
    TicketMessage.objects.create(ticket=t, author_type='staff', author=ctx.user, body=body['body'], internal=body['internal'])
    t.updated_at = now()
    if not body['internal']:
        t.status = 'waiting_on_customer'
    t.save()
    if not body['internal'] and t.contact_email:
        send_email(t.contact_email, f'Update on {t.number}', body['body'], organization=t.organization_id)


# ---------- Policies (FR-29) ----------
@router.get('/api/console/policies')
def policies(ctx):
    require_staff(ctx, 'console.view')
    return [to_dict(p) for p in PolicyDocument.objects.order_by('type', '-created_at')]


@router.post('/api/console/policies')
def draft_policy(ctx):
    require_staff(ctx, 'policies.manage')
    body = validate(ctx.body, {'type': ['terms', 'privacy', 'refund', 'ai_notice', 'dpa'], 'version': 'string!', 'title': 'string!', 'body': 'text!',
                               'material_change': 'bool', 'summary_of_changes': 'text'})
    if not body['type']:
        fail(422, 'Choose a policy type.')
    if PolicyDocument.objects.filter(type=body['type'], version=body['version']).exists():
        fail(409, 'That version already exists.')
    doc = PolicyDocument.objects.create(**body, status='draft')
    audit(ctx, 'policy.drafted', target_type='policy_document', target_id=doc.id, context={'type': doc.type, 'version': doc.version})
    return to_dict(doc)


@router.post('/api/console/policies/<uuid:policy_id>/publish')
def publish_policy(ctx):
    require_staff(ctx, 'policies.manage')
    body = validate(ctx.body, {'effective_date': 'date!'})
    doc = PolicyDocument.objects.filter(id=ctx.params['policy_id'], status='draft').first() or fail(409, 'Only drafts can be published.')
    notified = 0
    with transaction.atomic():
        PolicyDocument.objects.filter(type=doc.type, status='published').update(status='retired')
        doc.status, doc.effective_date, doc.published_at = 'published', body['effective_date'], now()
        doc.save()
        if doc.material_change:
            for org_id in Subscription.objects.filter(status__in=ACCESS_STATUSES).values_list('organization_id', flat=True).distinct():
                for email in org_emails(org_id, 'org.manage'):
                    send_email(email, f'Update to our {doc.title}',
                               f"We are updating our {doc.title} (version {doc.version}), effective {body['effective_date']}.\n\n"
                               f"What's changing: {doc.summary_of_changes or 'See the updated policy.'}\n\n"
                               f"Read it at {settings.NOVU['APP_URL']}/policies/{doc.type}. Your administrator will be asked to review it on next sign-in.", organization=org_id)
                    PolicyNotice.objects.create(policy_document=doc, organization_id=org_id, email=email)
                    notified += 1
        audit(ctx, 'policy.published', target_type='policy_document', target_id=doc.id,
              context={'type': doc.type, 'version': doc.version, 'effective_date': body['effective_date'], 'material': doc.material_change, 'notified': notified})
    return {'ok': True, 'notified': notified}


# ---------- Retention and legal holds (FR-23, PR-09) ----------
@router.get('/api/console/retention')
def retention(ctx):
    require_staff(ctx, 'console.view')
    return {
        'schedules': [to_dict(s, legal_name=s.organization.legal_name if s.organization else None)
                      for s in RetentionSchedule.objects.select_related('organization').order_by('product_code', 'record_class')],
        'holds': [to_dict(h, legal_name=h.organization.legal_name) for h in LegalHold.objects.select_related('organization').order_by('released_at', '-created_at')],
        'runs': [to_dict(r, legal_name=r.organization.legal_name) for r in DeletionRun.objects.select_related('organization').order_by('-ran_at')[:100]],
        'classes': {code: record_classes(code) for code in PRODUCTS},
    }


@router.post('/api/console/retention')
def create_schedule(ctx):
    require_staff(ctx, 'retention.manage')
    body = validate(ctx.body, {'product_code': list(PRODUCTS), 'organization_id': 'string', 'record_class': 'string!', 'retain_days': 'int',
                               'action': ['delete', 'retain'], 'note': 'text'})
    if body['record_class'] in PROTECTED_CLASSES:
        fail(422, 'Billing, tax, acceptance, audit and security records are kept under lawful recordkeeping rules.')
    if not body['product_code'] or body['record_class'] not in record_classes(body['product_code']):
        fail(422, 'Choose a product and one of its record classes.')
    org_id = _uuid_or_none(body['organization_id'])
    if body['organization_id'] and not (org_id and Organization.objects.filter(id=org_id).exists()):
        fail(422, 'Organization not found.', {'organization_id': 'Not found.'})
    schedule = RetentionSchedule.objects.create(product_code=body['product_code'], organization_id=org_id, record_class=body['record_class'],
                                                retain_days=body['retain_days'], action=body['action'] or 'delete', note=body['note'], created_by=ctx.user)
    audit(ctx, 'retention.drafted', org_id, 'retention_schedule', schedule.id, body)
    return to_dict(schedule)


@router.post('/api/console/retention/<uuid:schedule_id>/confirm')
def confirm_schedule(ctx):
    require_staff(ctx, 'retention.manage')
    body = validate(ctx.body, {'confirmation_note': 'text!'})
    s = RetentionSchedule.objects.filter(id=ctx.params['schedule_id'], confirmed=False).first() or fail(409, 'Schedule already confirmed.')
    if s.action == 'delete' and s.retain_days is None:
        fail(422, 'A deletion schedule needs a confirmed retention period.')
    s.confirmed, s.note = True, ' — '.join(filter(None, [s.note, body['confirmation_note']]))
    s.save()
    audit(ctx, 'retention.confirmed', s.organization_id, 'retention_schedule', s.id, body)


@router.delete('/api/console/retention/<uuid:schedule_id>')
def remove_schedule(ctx):
    require_staff(ctx, 'retention.manage')
    s = RetentionSchedule.objects.filter(id=ctx.params['schedule_id']).first() or fail(404, 'Schedule not found.')
    s.delete()
    audit(ctx, 'retention.removed', s.organization_id, 'retention_schedule', ctx.params['schedule_id'])


@router.post('/api/console/holds')
def place_hold(ctx):
    require_staff(ctx, 'retention.manage')
    body = validate(ctx.body, {'organization_id': 'string!', 'scope': 'string!', 'reason': 'text!'})
    org_id = _uuid_or_none(body['organization_id'])
    if not (org_id and Organization.objects.filter(id=org_id).exists()):
        fail(422, 'Organization not found.', {'organization_id': 'Not found.'})
    hold = LegalHold.objects.create(organization_id=org_id, scope=body['scope'], reason=body['reason'], placed_by=ctx.user)
    audit(ctx, 'legal_hold.placed', org_id, 'legal_hold', hold.id, body)
    return to_dict(hold)


@router.post('/api/console/holds/<uuid:hold_id>/release')
def release_hold(ctx):
    require_staff(ctx, 'retention.manage')
    hold = LegalHold.objects.filter(id=ctx.params['hold_id'], released_at__isnull=True).first() or fail(409, 'Hold already released.')
    hold.released_at, hold.released_by = now(), ctx.user
    hold.save()
    audit(ctx, 'legal_hold.released', hold.organization_id, 'legal_hold', hold.id)


# ---------- Audit, outbox, jobs, reference data ----------
@router.get('/api/console/audit')
def audit_log(ctx):
    require_staff(ctx, 'audit.read')
    q = ctx.query
    qs = AuditEvent.objects.all()
    if q.get('org'):
        qs = qs.filter(organization_id=q['org'])
    if q.get('event'):
        qs = qs.filter(event__startswith=q['event'])
    if q.get('actor'):
        qs = qs.filter(actor_id__in=[str(i) for i in User.objects.filter(email__icontains=q['actor']).values_list('id', flat=True)])
    for key, lookup in (('from', 'at__date__gte'), ('to', 'at__date__lte')):
        if q.get(key):
            try:
                qs = qs.filter(**{lookup: dt.date.fromisoformat(q[key])})
            except ValueError:
                fail(422, f'Invalid {key} date.')
    events = list(qs.order_by('-seq')[:300])
    emails = {str(k): v for k, v in User.objects.filter(id__in={e.actor_id for e in events if e.actor_id}).values_list('id', 'email')}
    names = {str(k): v for k, v in Organization.objects.filter(id__in={e.organization_id for e in events if e.organization_id}).values_list('id', 'legal_name')}
    audit(ctx, 'audit.searched', context={k: q[k] for k in q})
    return [to_dict(e, actor_email=emails.get(e.actor_id), legal_name=names.get(e.organization_id)) for e in events]


@router.get('/api/console/audit/verify')
def audit_verify(ctx):
    require_staff(ctx, 'audit.read')
    return verify_chain()


@router.get('/api/console/outbox')
def outbox(ctx):
    require_staff(ctx, 'console.view')
    from ..models import EmailOutbox
    return [to_dict(m) for m in EmailOutbox.objects.order_by('-created_at')[:200]]


@router.get('/api/console/feedback')
def feedback(ctx):
    require_staff(ctx, 'console.view')
    return [{'id': str(f.id), 'category': f.category, 'body': f.body, 'created_at': iso(f.created_at), 'legal_name': f.organization.legal_name if f.organization else None}
            for f in Feedback.objects.select_related('organization').order_by('-created_at')[:200]]


@router.post('/api/console/jobs/renewals')
def job_renewals(ctx):
    require_staff(ctx, 'jobs.run')
    audit(ctx, 'job.renewals_run')
    return run_renewals(ctx)


@router.post('/api/console/jobs/retention')
def job_retention(ctx):
    require_staff(ctx, 'jobs.run')
    audit(ctx, 'job.retention_run')
    return {'deleted': run_retention(ctx)}


@router.post('/api/console/subscriptions/<uuid:subscription_id>/shift-period')
def shift_period(ctx):
    """Development helper: moves a subscription's period end so renewal behaviour can be exercised without waiting."""
    require_staff(ctx, 'jobs.run')
    if not settings.DEBUG:
        fail(404, 'Not available.')
    body = validate(ctx.body, {'days_from_now': 'int'})
    sub = Subscription.objects.filter(id=ctx.params['subscription_id']).first() or fail(404, 'Subscription not found.')
    end = now() + dt.timedelta(days=body['days_from_now'] or 0)
    sub.current_period_end = end
    sub.cancel_at = end if sub.cancel_at else None
    sub.grace_until = end if sub.grace_until else None
    sub.save()
    audit(ctx, 'dev.subscription_period_shifted', sub.organization_id, 'subscription', sub.id, {'end': end})
    return {'ok': True, 'current_period_end': iso(end)}


@router.get('/api/console/holidays')
def holidays(ctx):
    require_staff(ctx, 'console.view')
    return [{'date': iso(h.date), 'name': h.name} for h in Holiday.objects.order_by('date')]


@router.post('/api/console/holidays')
def save_holiday(ctx):
    require_staff(ctx, 'retention.manage')
    body = validate(ctx.body, {'date': 'date!', 'name': 'string!'})
    Holiday.objects.update_or_create(date=body['date'], defaults={'name': body['name']})
    audit(ctx, 'holiday.saved', context=body)


@router.delete('/api/console/holidays/<str:day>')
def delete_holiday(ctx):
    require_staff(ctx, 'retention.manage')
    try:
        Holiday.objects.filter(date=dt.date.fromisoformat(ctx.params['day'])).delete()
    except ValueError:
        fail(422, 'Invalid date.')
    audit(ctx, 'holiday.removed', context=ctx.params)


@router.get('/api/console/staff')
def staff(ctx):
    require_staff(ctx, 'staff.manage')
    return {'staff': [to_dict(u, exclude=('password', 'last_login', 'sessions_revoked_at')) for u in User.objects.filter(staff_role__isnull=False).order_by('created_at')],
            'roles': STAFF_PERMISSIONS}


@router.post('/api/console/staff')
def add_staff(ctx):
    require_staff(ctx, 'staff.manage')
    body = validate(ctx.body, {'name': 'string!', 'email': 'email!', 'staff_role': list(STAFF_PERMISSIONS), 'password': 'string!'})
    if not body['staff_role']:
        fail(422, 'Choose a role.')
    password_errors(body['password'])
    if User.objects.filter(email__iexact=body['email']).exists():
        fail(409, 'A user with this email already exists.')
    user = User.objects.create_user(body['email'], body['name'], body['password'], staff_role=body['staff_role'])
    audit(ctx, 'staff.created', target_type='user', target_id=user.id, context={'role': body['staff_role']})


@router.patch('/api/console/staff/<uuid:user_id>')
def update_staff(ctx):
    require_staff(ctx, 'staff.manage')
    body = validate(ctx.body, {'staff_role': list(STAFF_PERMISSIONS), 'status': ['active', 'disabled']})
    if ctx.params['user_id'] == ctx.user.id:
        fail(409, 'You cannot change your own staff access.')
    user = User.objects.filter(id=ctx.params['user_id'], staff_role__isnull=False).first() or fail(404, 'Staff member not found.')
    fields = {k: v for k, v in body.items() if v}
    for k, v in fields.items():
        setattr(user, k, v)
    if fields.get('status') == 'disabled':
        user.sessions_revoked_at = now()
    user.save()
    audit(ctx, 'staff.updated', target_type='user', target_id=user.id, context=fields)


@router.get('/api/console/integrations')
def integrations(ctx):
    require_staff(ctx, 'console.view')
    enabled = dict(OrgIntegration.objects.filter(enabled=True).values('integration_id').annotate(n=Count('organization')).values_list('integration_id', 'n'))
    return [to_dict(i, enabled_orgs=enabled.get(i.id, 0)) for i in Integration.objects.order_by('category', 'name')]


@router.patch('/api/console/integrations/<str:code>')
def update_integration(ctx):
    require_staff(ctx, 'policies.manage')
    body = validate(ctx.body, {'availability': 'string', 'provider': 'string', 'terms_url': 'string', 'description': 'text'})
    fields = {k: v for k, v in body.items() if v is not None}
    if not Integration.objects.filter(code=ctx.params['code']).update(**fields):
        fail(404, 'Integration not found.')
    audit(ctx, 'integration.updated', target_type='integration', target_id=ctx.params['code'], context=fields)
