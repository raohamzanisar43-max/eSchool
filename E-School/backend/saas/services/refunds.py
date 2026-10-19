"""Refund cases (FR-10 – FR-16, PR-01, PR-02)."""
from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum

from ..api import fail, now
from ..audit import audit
from ..models import Holiday, Order, Payment, RefundCase, RefundMessage
from ..notify import notify_staff, send_email
from ..rules import add_workdays
from .billing import fmt_date, money, next_number

cfg = settings.NOVU

# There is deliberately no "customer did not use the service" reason (PR-02).
REFUND_REASONS = {
    'failed_activation': 'Service could not be activated',
    'duplicate_charge': 'Duplicate charge',
    'incorrect_amount': 'Incorrect amount charged',
    'unauthorized_txn': 'Unauthorized transaction',
    'material_service_fault': 'Service fault prevented reasonable use and was not fixed in reasonable time',
    'renewal_after_cancellation': 'Renewal charged after timely cancellation',
    'billing_error': 'Other billing error',
    'service_failure': 'Service failure',
    'statutory_right': 'Right under applicable law',
    'special_service_partial': 'Undelivered setup, implementation, training or other service',
    'other': 'Other',
}

DECLINE_BASES = {
    'not_attributable': 'Issue not attributable to Novu Labs',
    'remedied': 'Fault was remedied within a reasonable time',
    'unverified': 'Could not verify the claim after requesting information',
    'duplicate_request': 'Duplicate of another request',
    'outside_policy': 'Outside voluntary policy and no statutory remedy applies',
}


def holidays():
    return frozenset(Holiday.objects.values_list('date', flat=True))


def find_payment_by_ref(ref):
    if not ref:
        return None
    return (Payment.objects.select_related('invoice')
            .filter(Q(reference__iexact=ref) | Q(gateway_ref=ref) | Q(bank_reference=ref) | Q(invoice__number__iexact=ref))
            .order_by('-paid_at', '-created_at').first())


def kind_for(payment):
    if not payment:
        return 'other'
    return {'initial': 'initial', 'renewal': 'renewal_dispute'}.get(payment.invoice.kind, 'special_service')


def within_voluntary_window(payment, kind, requested_at):
    """The 7-calendar-day window is voluntary. Requests outside it are flagged for review, never rejected (PR-01)."""
    if kind != 'initial' or not payment or not payment.paid_at:
        return None
    first = Payment.objects.filter(organization_id=payment.organization_id, paid_at__isnull=False).order_by('paid_at').values_list('paid_at', flat=True).first()
    return (requested_at - (first or payment.paid_at)).total_seconds() <= cfg['REFUND_WINDOW_DAYS'] * 86400


def open_refund_case(ctx, organization, payment, kind, reason_code, description, account_email,
                     transaction_ref=None, transaction_date=None, product_code=None, created_by=None):
    with transaction.atomic():
        at = now()
        case = RefundCase.objects.create(
            number=next_number('refund', 'RF'), organization_id=organization, payment=payment, kind=kind, reason_code=reason_code,
            description=description, account_email=account_email, transaction_ref=transaction_ref or payment.reference,
            transaction_date=transaction_date or (payment.paid_at.date() if payment and payment.paid_at else None), product_code=product_code,
            within_voluntary_window=within_voluntary_window(payment, kind, at), status='submitted', requested_at=at, complete_at=at,
            response_due=add_workdays(at, cfg['REFUND_RESPONSE_WORKDAYS'], holidays()), created_by=created_by)
        RefundMessage.objects.create(refund_case=case, author_type='customer' if ctx.user else 'system', author=ctx.user, body=description)
        audit(ctx, 'refund.submitted', organization, 'refund_case', case.id,
              {'kind': kind, 'reasonCode': reason_code, 'within_window': case.within_voluntary_window})
    send_email(account_email, f'Refund request {case.number} received',
               f"We received your refund request {case.number} for transaction {case.transaction_ref}.\n"
               f"We aim to respond to complete requests within {cfg['REFUND_RESPONSE_WORKDAYS']} working days (by {fmt_date(case.response_due)}). "
               'We may ask for information that helps us verify or diagnose the issue.', organization=organization)
    notify_staff('billing', f'New refund request {case.number}', f'{REFUND_REASONS[reason_code]} — respond by {fmt_date(case.response_due)}.')
    return case


def _get(case_id, statuses):
    case = RefundCase.objects.filter(id=case_id).first() or fail(404, 'Refund case not found.')
    if case.status not in statuses:
        fail(409, f'Case is {case.status}.')
    return case


def request_info(ctx, case_id, message):
    case = _get(case_id, ['submitted', 'under_review'])
    case.status, case.complete_at, case.response_due = 'info_requested', None, None
    case.save()
    RefundMessage.objects.create(refund_case=case, author_type='staff', author=ctx.user, body=message)
    audit(ctx, 'refund.info_requested', case.organization_id, 'refund_case', case.id)
    send_email(case.account_email, f'More information needed for {case.number}',
               f'{message}\n\nReply from the portal (Billing → Refund requests) or through support. Please do not send full card numbers or CVV.',
               organization=case.organization_id)


def customer_reply(ctx, case_id, message):
    case = _get(case_id, ['info_requested', 'submitted', 'under_review'])
    RefundMessage.objects.create(refund_case=case, author_type='customer', author=ctx.user, body=message)
    if case.status == 'info_requested':
        at = now()
        case.status, case.complete_at, case.response_due = 'under_review', at, add_workdays(at, cfg['REFUND_RESPONSE_WORKDAYS'], holidays())
        case.save()
    audit(ctx, 'refund.customer_reply', case.organization_id, 'refund_case', case.id)


def refunded_amount(payment_id):
    return RefundCase.objects.filter(payment_id=payment_id, status='settled').aggregate(s=Sum('amount_approved'))['s'] or 0


def decide(ctx, case_id, decision, basis, rationale, amount, terminate_subscription, statutory_rights_checked):
    case = _get(case_id, ['submitted', 'under_review'])
    payment = case.payment
    if decision == 'declined':
        if basis not in DECLINE_BASES:
            fail(422, 'Choose a basis for declining.')
        # PR-01/PR-02: declines require confirming that statutory remedies were considered.
        if not statutory_rights_checked:
            fail(422, 'Confirm that mandatory statutory remedies were considered before declining.')
    else:
        if basis not in REFUND_REASONS:
            fail(422, 'Choose the approved reason.')
        if not isinstance(amount, int) or amount <= 0:
            fail(422, 'Enter the approved amount.')
        if payment and amount > payment.amount - refunded_amount(payment.id):
            fail(422, 'Amount exceeds the refundable balance of the payment.')
    at = now()
    declined = decision == 'declined'
    case.status = 'declined' if declined else 'approved'
    case.decision, case.decision_basis, case.decision_rationale = decision, basis, rationale
    case.decided_by, case.decided_at = ctx.user, at
    case.amount_approved = None if declined else amount
    case.terminate_subscription = bool(terminate_subscription)
    case.initiation_due = None if declined else add_workdays(at, cfg['REFUND_INITIATE_WORKDAYS'], holidays())
    case.save()
    audit(ctx, 'refund.decided', case.organization_id, 'refund_case', case.id, {'decision': decision, 'basis': basis, 'amount': amount})
    if declined:
        outcome = (f'We have reviewed refund request {case.number} and are unable to approve it.\n\nReason: {DECLINE_BASES[basis]}\n{rationale}\n\n'
                   'This decision does not affect any rights you have under applicable law. You can reply through support if you have more information.')
    else:
        outcome = (f"Refund request {case.number} is {'partially approved' if decision == 'partially_approved' else 'approved'} for "
                   f"{money(amount, payment.currency if payment else 'PKR')}.\n\n{rationale}\n\nWe will initiate the refund to the original payment method "
                   f"(or a verified lawful alternative) within {cfg['REFUND_INITIATE_WORKDAYS']} working days. Bank or provider settlement times may vary.")
    send_email(case.account_email, f'Decision on refund request {case.number}', outcome, organization=case.organization_id)


def initiate(ctx, case_id, method, provider_ref):
    case = _get(case_id, ['approved', 'failed'])
    case.status, case.refund_method, case.provider_ref, case.initiated_at = 'initiated', method, provider_ref, now()
    case.save()
    audit(ctx, 'refund.initiated', case.organization_id, 'refund_case', case.id, {'method': method, 'provider_ref': provider_ref})
    send_email(case.account_email, f'Refund {case.number} initiated',
               f'Your refund has been initiated (reference {provider_ref}). Settlement to your account depends on your bank or payment provider.',
               organization=case.organization_id)


def settle(ctx, case_id, outcome):
    with transaction.atomic():
        case = _get(case_id, ['initiated'])
        if outcome == 'failed':
            case.status = 'failed'
            case.save(update_fields=['status'])
            audit(ctx, 'refund.failed', case.organization_id, 'refund_case', case.id)
            return
        case.status, case.settled_at = 'settled', now()
        case.save()
        if case.payment_id:
            payment = case.payment
            invoice = payment.invoice
            invoice.refunded += case.amount_approved
            invoice.status = 'refunded' if invoice.refunded >= invoice.total else 'partially_refunded'
            invoice.save(update_fields=['refunded', 'status'])
            payment.status = 'refunded' if invoice.refunded >= payment.amount else 'partially_refunded'
            payment.save(update_fields=['status'])
            sub = invoice.subscription
            if case.terminate_subscription and sub and sub.status in ('active', 'cancel_scheduled', 'past_due'):
                sub.status, sub.ended_at, sub.auto_renew = 'terminated', now(), False
                sub.save()
                Order.objects.filter(id=sub.order_id).update(status='ended')
                audit(ctx, 'subscription.terminated', sub.organization_id, 'subscription', sub.id, {'refund': case.number})
        audit(ctx, 'refund.settled', case.organization_id, 'refund_case', case.id, {'amount': case.amount_approved})
    send_email(case.account_email, f'Refund {case.number} completed',
               f'Your refund of {money(case.amount_approved)} has been completed by the payment provider.', organization=case.organization_id)


def propose(case):
    """FR-16: undelivered service lines in full, plus the unused share of the subscription period."""
    if not case.payment_id:
        return {'lines': [], 'proposed': 0, 'refundable': 0}
    payment = case.payment
    invoice = payment.invoice
    sub = invoice.subscription
    order = invoice.order or (sub.order if sub else None)
    tax_factor = invoice.total / invoice.subtotal if invoice.subtotal else 1
    if invoice.kind == 'renewal':
        lines = [{'kind': 'subscription', 'description': f'Renewal {invoice.number}', 'amount': invoice.subtotal, 'delivery_status': 'in_progress'}]
    else:
        lines = [{'id': str(line.id), 'kind': line.kind, 'description': line.description, 'amount': line.amount, 'delivery_status': line.delivery_status}
                 for line in order.lines.all()]
    for line in lines:
        refundable, basis = 0, 'Delivered'
        if line['kind'] == 'subscription':
            start = invoice.period_start or (sub.current_period_start if sub else None)
            end = invoice.period_end or (sub.current_period_end if sub else None)
            if start and end and sub and sub.status in ('active', 'cancel_scheduled', 'past_due'):
                unused = max(0.0, min(1.0, (end - now()) / (end - start)))
                refundable, basis = round(line['amount'] * unused), f'{round(unused * 100)}% of the period unused'
            elif not sub:
                refundable, basis = line['amount'], 'Not activated'
        elif line['delivery_status'] == 'not_started':
            refundable, basis = line['amount'], 'Not delivered'
        elif line['delivery_status'] == 'in_progress':
            basis = 'Partly delivered — assess manually'
        line['refundable'], line['basis'] = round(refundable * tax_factor), basis
    balance = payment.amount - refunded_amount(payment.id)
    return {'lines': lines, 'proposed': min(balance, sum(line['refundable'] for line in lines)), 'refundable': balance}
