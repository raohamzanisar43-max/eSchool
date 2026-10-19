"""Orders, acceptance, payments, activation, renewals and cancellations (FR-01 – FR-09, FR-17, PR-03, PR-04)."""
import datetime as dt

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from ..api import fail, now
from ..audit import audit
from ..models import (Acceptance, Cancellation, Counter, Invoice, Order, OrderLine, Payment, PlanPrice, PolicyDocument, Product,
                      Subscription)
from ..notify import notify_org, notify_staff, send_email
from ..payments import start_gateway_checkout
from ..rules import add_months

REQUIRED_ORDER_POLICIES = ['terms', 'refund', 'privacy']
ACCESS_STATUSES = Subscription.ACCESS_STATUSES
cfg = settings.NOVU


def money(minor, currency='PKR'):
    return f'{currency} {minor / 100:,.2f}'


def fmt_date(value):
    return timezone.localtime(value).strftime('%d %b %Y') if isinstance(value, dt.datetime) else str(value)


def tax_on(amount, bp):
    return (amount * bp + 5000) // 10000


def next_number(name, prefix):
    with transaction.atomic():
        counter, _ = Counter.objects.select_for_update().get_or_create(name=name)
        Counter.objects.filter(name=name).update(value=F('value') + 1)
        return f'{prefix}-{counter.value + 1:05d}'


def current_policy(policy_type):
    return PolicyDocument.objects.filter(type=policy_type, status='published').order_by('-published_at').first()


def disclosure_for(order, lines):
    """FR-01 / FR-07: the disclosure shown at checkout is stored verbatim with each acceptance."""
    renewal = {'period_months': order.renewal_period_months, 'amount': order.renewal_amount, 'currency': order.currency} if order.auto_renew else None
    return {
        'product': order.product.name, 'term_months': order.term_months, 'currency': order.currency,
        'lines': [{'kind': line.kind, 'description': line.description, 'amount': line.amount} for line in lines],
        'subtotal': order.subtotal, 'tax': order.tax, 'total': order.total,
        'seats': order.seats, 'features': order.features, 'limits': order.limits, 'support_commitment': order.support_commitment,
        'renewal': renewal,
        'renewal_text': (f"Renews automatically every {renewal['period_months']} month(s) at {money(renewal['amount'], renewal['currency'])} (including tax) "
                         'until cancelled. Cancel any time before the renewal date to stop the next charge.') if renewal
        else f'Does not renew automatically. Access ends after {order.term_months} month(s) unless you place a new order.',
        'contract_ref': order.contract_ref, 'sla_schedule_ref': order.sla_schedule_ref, 'governing_law': order.governing_law,
    }


def quote_plan_price(price, auto_renew):
    subtotal = price.amount + price.setup_fee
    tax = tax_on(subtotal, price.tax_rate_bp)
    return {'subtotal': subtotal, 'tax': tax, 'total': subtotal + tax,
            'renewal_amount': price.amount + tax_on(price.amount, price.tax_rate_bp) if auto_renew else None}


def create_self_serve_order(ctx, org_id, plan_price_id, auto_renew):
    price = PlanPrice.objects.select_related('plan').filter(id=plan_price_id, active=True, plan__status='active').first()
    if not price:
        fail(404, 'That plan is no longer available.')
    if Subscription.objects.filter(organization_id=org_id, product_id=price.plan.product_id, status__in=ACCESS_STATUSES).exists():
        fail(409, 'You already have an active subscription for this product.')
    q = quote_plan_price(price, auto_renew)
    with transaction.atomic():
        order = Order.objects.create(
            organization_id=org_id, product_id=price.plan.product_id, plan_price=price, source='self_serve', seats=price.user_limit,
            term_months=price.interval_months, currency=price.currency, subtotal=q['subtotal'], tax=q['tax'], total=q['total'],
            tax_rate_bp=price.tax_rate_bp, auto_renew=bool(auto_renew), renewal_period_months=price.interval_months if auto_renew else None,
            renewal_amount=q['renewal_amount'], support_commitment=price.support_commitment, features=price.features,
            limits={'users': price.user_limit, 'records': price.record_limit}, governing_law=cfg['OPERATOR']['governingLaw'],
            status='pending_acceptance', created_by=ctx.user)
        OrderLine.objects.create(order=order, kind='subscription', description=f'{price.plan.name} — {price.interval_months} month(s)', amount=price.amount)
        if price.setup_fee:
            OrderLine.objects.create(order=order, kind='setup', description='One-time setup', amount=price.setup_fee)
    return order


def accept_order(ctx, org_id, order_id, accepted_policy_ids, confirm_renewal, payment_method):
    """FR-02: acceptance ties organization, accepting user, order and exact policy versions together."""
    order = Order.objects.select_related('product').filter(id=order_id, organization_id=org_id).first()
    if not order:
        fail(404, 'Order not found.')
    if order.status != 'pending_acceptance':
        fail(409, 'This order has already been accepted.')
    required = [p for p in map(current_policy, REQUIRED_ORDER_POLICIES) if p]
    accepted = {str(i) for i in (accepted_policy_ids or [])}
    missing = [p for p in required if str(p.id) not in accepted]
    if missing:
        fail(422, f"Please review and accept: {', '.join(p.title for p in missing)}.")
    # PR-04: automatic renewal is only enabled when the customer explicitly confirms the disclosed renewal terms.
    if order.auto_renew and not confirm_renewal:
        fail(422, 'Please confirm the automatic renewal terms, or choose a plan without automatic renewal.')
    if order.total > 0 and payment_method not in ('safepay', 'bank_transfer'):
        fail(422, 'Choose a payment method.')

    disclosure = disclosure_for(order, list(order.lines.all()))
    with transaction.atomic():
        for policy in required:
            Acceptance.objects.create(organization_id=org_id, order=order, user=ctx.user, policy_document=policy,
                                      ip=ctx.ip, user_agent=ctx.user_agent, disclosure_snapshot=disclosure)
        order.status = 'pending_payment'
        order.save(update_fields=['status'])
        audit(ctx, 'order.accepted', org_id, 'order', order.id,
              {'policies': [f'{p.type}@{p.version}' for p in required], 'auto_renew': order.auto_renew, 'total': order.total})
        invoice = issue_invoice(org_id, 'initial', order.currency, order.subtotal, order.tax, order=order)
        if order.total == 0:
            activate_order(ctx, order, 'no_charge')
            invoice.status = 'paid'
            invoice.save(update_fields=['status'])
            return {'invoice': invoice, 'payment': None, 'checkout': None}
        payment = create_payment(invoice, payment_method)
    return {'invoice': invoice, 'payment': payment, 'checkout': checkout_for(payment)}


def issue_invoice(org_id, kind, currency, subtotal, tax, order=None, subscription=None, period_start=None, period_end=None, due_days=7):
    return Invoice.objects.create(
        organization_id=org_id, order=order, subscription=subscription, number=next_number('invoice', 'INV'), kind=kind,
        period_start=period_start, period_end=period_end, currency=currency, subtotal=subtotal, tax=tax, total=subtotal + tax,
        status='open', due_at=now() + dt.timedelta(days=due_days))


def create_payment(invoice, method):
    return Payment.objects.create(invoice=invoice, organization_id=invoice.organization_id, method=method, status='pending',
                                  amount=invoice.total, currency=invoice.currency, reference=next_number('payment', 'PAY'))


def checkout_for(payment):
    if payment.method == 'bank_transfer':
        return {'method': 'bank_transfer', 'reference': payment.reference, 'amount': payment.amount, 'currency': payment.currency,
                'bank': cfg['PAYMENTS']['BANK']}
    redirect_url, gateway_ref = start_gateway_checkout(payment)
    payment.gateway_ref = gateway_ref
    payment.save(update_fields=['gateway_ref'])
    return {'method': 'safepay', 'redirectUrl': redirect_url}


def mark_payment_paid(ctx, payment_id, gateway_ref=None, bank_reference=None, reconciled_by=None):
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related('invoice').filter(id=payment_id).first()
        if not payment:
            fail(404, 'Payment not found.')
        if payment.status == 'paid':
            return payment
        if payment.status not in ('pending', 'awaiting_reconciliation', 'failed'):
            fail(409, f'Payment is {payment.status}.')
        payment.status, payment.paid_at = 'paid', now()
        payment.gateway_ref = gateway_ref or payment.gateway_ref
        payment.bank_reference = bank_reference or payment.bank_reference
        payment.reconciled_by = reconciled_by
        payment.save()
        invoice = payment.invoice
        invoice.status = 'paid'
        invoice.save(update_fields=['status'])
        audit(ctx, 'payment.paid', payment.organization_id, 'payment', payment.id,
              {'method': payment.method, 'amount': payment.amount, 'reference': payment.reference, 'gatewayRef': gateway_ref, 'bankReference': bank_reference})
        _on_invoice_paid(ctx, invoice, payment)
        return payment


def _on_invoice_paid(ctx, invoice, payment):
    from .refunds import open_refund_case
    if invoice.kind == 'initial':
        order = invoice.order
        if order.status == 'pending_payment':
            activate_order(ctx, order, f'payment:{payment.reference}')
    elif invoice.kind == 'renewal':
        sub = invoice.subscription
        timely = timely_cancellation(sub, invoice.period_start)
        if timely:
            # PR-03: a renewal charge after valid, timely cancellation is opened for reversal review automatically.
            open_refund_case(system_ctx(), organization=sub.organization_id, payment=payment, kind='renewal_dispute', reason_code='renewal_after_cancellation',
                             description=f'Automatic review: renewal {invoice.number} was paid after cancellation submitted on {fmt_date(timely.submitted_at)}.',
                             account_email=timely.account_email)
            return
        sub.status, sub.current_period_start, sub.current_period_end, sub.grace_until = 'active', invoice.period_start, invoice.period_end, None
        sub.save()
        audit(ctx, 'subscription.renewed', sub.organization_id, 'subscription', sub.id, {'invoice': invoice.number, 'period_end': invoice.period_end})
        notify_org(sub.organization_id, 'Your subscription has renewed',
                   f'Thank you. Invoice {invoice.number} is paid and your access continues until {fmt_date(invoice.period_end)}.')


def activate_order(ctx, order, basis):
    """FR-03: activation after acceptance and successful payment or an approved arrangement."""
    start = now()
    sub = Subscription.objects.create(organization_id=order.organization_id, order=order, product_id=order.product_id, status='active',
                                      activated_at=start, current_period_start=start, current_period_end=add_months(start, order.term_months),
                                      auto_renew=order.auto_renew, activation_basis=basis)
    order.status = 'active'
    order.save(update_fields=['status'])
    Invoice.objects.filter(order=order, subscription__isnull=True).update(subscription=sub)
    audit(ctx, 'subscription.activated', order.organization_id, 'subscription', sub.id, {'basis': basis, 'period_end': sub.current_period_end})
    product = Product.objects.get(id=order.product_id).name
    notify_org(order.organization_id, f'{product} is active',
               f"Your {product} subscription is active until {fmt_date(sub.current_period_end)}.\n\nGetting started:\n"
               f"1. Sign in at {cfg['APP_URL']}/app\n2. Invite your team from Team & roles and give each person a suitable role.\n"
               '3. Add or import your records.\n\nNeed help? Open a support request from the portal.')
    return sub


def has_access(org_id, product_code):
    return Subscription.objects.filter(organization_id=org_id, product__code=product_code, status__in=ACCESS_STATUSES).exists()


def timely_cancellation(sub, boundary):
    return Cancellation.objects.filter(subscription=sub, status__in=['submitted', 'confirmed'], submitted_at__lt=boundary).order_by('submitted_at').first()


def renewal_disclosed(order):
    for snapshot in Acceptance.objects.filter(order=order, policy_document__type='terms').values_list('disclosure_snapshot', flat=True):
        renewal = (snapshot or {}).get('renewal')
        if renewal and renewal.get('period_months') == order.renewal_period_months and renewal.get('amount') == order.renewal_amount:
            return True
    return False


def system_ctx():
    class System:
        user = None
        ip = None
        actor_type = 'system'
    return System()


def void_invoice(invoice):
    invoice.status = 'void'
    invoice.save(update_fields=['status'])
    Payment.objects.filter(invoice=invoice, status__in=['pending', 'awaiting_reconciliation']).update(status='cancelled')


def end_subscription(ctx, sub, status, reason):
    sub.status, sub.ended_at, sub.auto_renew = status, now(), False
    sub.save()
    Order.objects.filter(id=sub.order_id).update(status='ended')
    for invoice in Invoice.objects.filter(subscription=sub, kind='renewal', status='open'):
        void_invoice(invoice)
    audit(ctx, f'subscription.{status}', sub.organization_id, 'subscription', sub.id, {'reason': reason})
    notify_org(sub.organization_id, 'Your subscription has ended',
               f'Your subscription access ended on {fmt_date(now())} ({reason}). Owners and administrators can still sign in to export '
               'your data from Data & privacy, subject to the retention schedule for your product.')


def run_renewals(ctx=None, at=None):
    """Renewal engine (FR-07, FR-09, PR-03, PR-04). Safe to run repeatedly; `at` is injectable for tests."""
    ctx = ctx or system_ctx()
    at = at or now()
    summary = {'invoiced': 0, 'pastDue': 0, 'expired': 0, 'blocked': 0}
    for sub in Subscription.objects.filter(status__in=ACCESS_STATUSES).select_related('order'):
        with transaction.atomic():
            order = sub.order
            if sub.status == 'cancel_scheduled':
                if sub.cancel_at <= at:
                    end_subscription(ctx, sub, 'expired', 'cancelled by customer')
                    summary['expired'] += 1
                continue
            if sub.status == 'past_due':
                if sub.grace_until <= at:
                    end_subscription(ctx, sub, 'expired', 'renewal invoice unpaid')
                    summary['expired'] += 1
                continue
            held = timely_cancellation(sub, sub.current_period_end) is not None
            has_renewal = Invoice.objects.filter(subscription=sub, kind='renewal', period_start=sub.current_period_end, status__in=['open', 'paid']).exists()
            due = sub.current_period_end - dt.timedelta(days=cfg['RENEWAL_INVOICE_LEAD_DAYS']) <= at
            if sub.auto_renew and not held and not has_renewal and due:
                if not renewal_disclosed(order):
                    sub.auto_renew = False
                    sub.save(update_fields=['auto_renew'])
                    audit(ctx, 'renewal.blocked_no_disclosure', sub.organization_id, 'subscription', sub.id)
                    notify_staff('billing', 'Renewal blocked: no accepted renewal disclosure',
                                 f'Subscription {sub.id} was set to auto-renew but no accepted disclosure matches its renewal terms. It will not renew.')
                    summary['blocked'] += 1
                else:
                    period_end = add_months(sub.current_period_end, order.renewal_period_months)
                    subtotal = (order.renewal_amount * 10000 + (10000 + order.tax_rate_bp) // 2) // (10000 + order.tax_rate_bp)
                    invoice = issue_invoice(sub.organization_id, 'renewal', order.currency, subtotal, order.renewal_amount - subtotal, subscription=sub,
                                            period_start=sub.current_period_end, period_end=period_end, due_days=cfg['RENEWAL_INVOICE_LEAD_DAYS'])
                    last = Payment.objects.filter(organization_id=sub.organization_id, status='paid').order_by('-paid_at').first()
                    create_payment(invoice, last.method if last else 'bank_transfer')
                    audit(ctx, 'renewal.invoiced', sub.organization_id, 'invoice', invoice.id, {'amount': invoice.total, 'period_end': period_end})
                    notify_org(sub.organization_id, f'Renewal invoice {invoice.number}',
                               f'Your subscription renews on {fmt_date(sub.current_period_end)} for {money(invoice.total, invoice.currency)}, as disclosed '
                               'when you subscribed. Pay from Billing in the portal. To stop the renewal, cancel before that date.')
                    summary['invoiced'] += 1
            if sub.current_period_end <= at:
                unpaid = Invoice.objects.filter(subscription=sub, kind='renewal', period_start=sub.current_period_end, status='open').exists()
                if unpaid and not held:
                    sub.status, sub.grace_until = 'past_due', sub.current_period_end + dt.timedelta(days=cfg['RENEWAL_GRACE_DAYS'])
                    sub.save()
                    audit(ctx, 'subscription.past_due', sub.organization_id, 'subscription', sub.id)
                    notify_org(sub.organization_id, 'Renewal payment outstanding',
                               f"Your renewal invoice is unpaid. Access continues for {cfg['RENEWAL_GRACE_DAYS']} days while you arrange payment.")
                    summary['pastDue'] += 1
                else:
                    end_subscription(ctx, sub, 'expired', 'cancelled by customer' if held else 'term ended without renewal')
                    summary['expired'] += 1
    return summary


def apply_cancellation_to_subscription(ctx, cancellation, sub, effective_override=None):
    timely = cancellation.submitted_at < sub.current_period_end
    effective = effective_override or (now() if sub.status == 'past_due' else sub.current_period_end)
    sub.auto_renew, sub.cancel_at, sub.status = False, effective, 'cancel_scheduled'
    sub.save()
    for invoice in Invoice.objects.filter(subscription=sub, kind='renewal', status='open'):
        void_invoice(invoice)
    cancellation.subscription, cancellation.organization_id = sub, sub.organization_id
    cancellation.status, cancellation.effective_date, cancellation.renewal_stopped = 'confirmed', effective, timely
    cancellation.processed_at, cancellation.processed_by = now(), ctx.user
    cancellation.save()
    audit(ctx, 'cancellation.confirmed', sub.organization_id, 'cancellation', cancellation.id, {'effective': effective, 'renewal_stopped': timely})
    renewal_line = 'stopped' if timely else 'this request arrived after the renewal date; any renewal charge will be reviewed'
    send_email(cancellation.account_email, 'Cancellation confirmed',
               f'Your cancellation is confirmed.\n\nEffective date: {fmt_date(effective)}\nFuture renewal charges: {renewal_line}\n'
               f'Access: continues through {fmt_date(effective)}.\n\nPlease export your data before access ends (Data & privacy → Export).',
               organization=sub.organization_id)
    notify_org(sub.organization_id, 'Reminder: export your data before access ends',
               f'Access ends on {fmt_date(effective)}. Owners and administrators can export all records from Data & privacy.', 'export.run')
    if effective <= now():
        end_subscription(ctx, sub, 'expired', 'cancelled by customer')
