"""Initial catalogue, draft policies, integrations, holidays and a staff account."""
import datetime as dt
import secrets

from django.conf import settings
from django.db import transaction

from .api import now
from .models import Holiday, Integration, Plan, PlanPrice, PolicyDocument, Product, User
from .products import PRODUCTS


def _policies(op):
    # Draft text derived from the requirements baseline. Replace with the final, counsel-reviewed
    # policies (open item: legal review) by publishing new versions from the staff console.
    return {
        'terms': ('Terms and Conditions', f"""These terms apply between {op['legalName']} ("Novu Labs"), {op['address']}, and the customer organization named in an order.

1. Orders. Each order sets out the product, plan, authorized users, features, limits, fees, billing interval, taxes, term and support commitments. A signed agreement or product schedule takes precedence over these public terms where it says so.
2. Acceptance. The person accepting must be authorized to bind the customer organization.
3. Fees and renewal. Fees, taxes and any setup or usage charges are shown before you accept. A subscription renews automatically only if the renewal period and amount were disclosed and you accepted them at checkout or in your order.
4. Your content. You keep all rights in the records and files you upload. We process them only to deliver, secure and support the service, or as you authorize in writing. You are responsible for having lawful authority, giving required notices and keeping your records accurate.
5. Our software. A subscription gives access to the service; it does not transfer ownership of the software or its source code.
6. Acceptable use. We may restrict an account when reasonably necessary to stop abuse or protect the service, and will tell you when practicable.
7. Availability. No online service can guarantee absolute security or uninterrupted access. Uptime commitments or service credits apply only if included in a signed service-level schedule.
8. AI features. Optional AI features are disclosed before they send content to another provider. AI output needs human review and is not professional advice.
9. Liability. Any monetary limit on liability applies only if stated in your order or a signed agreement.
10. Law. These terms are governed by the laws of Pakistan, subject to any signed agreement and to mandatory protections that apply to you.
Contact: {op['supportEmail']}"""),
        'privacy': ('Privacy Policy', f"""{op['legalName']} ("Novu Labs") explains here how it handles personal information.

What we collect: account and contact details, organization information, billing and transaction references, support communications, and security and activity logs. We do not collect or store full card numbers or CVVs; card payments are handled by our payment provider.

Customer content: student, guardian, staff, legal matter, finance and other records uploaded by a customer organization are controlled by that organization. We process them on its behalf, only to provide, secure and support the service. We do not sell customer content or use it for independent advertising.

Service providers: we use providers for hosting, backup, email, authentication, analytics, support and payments, limited to those functions. [Hosting locations and subprocessors to be confirmed.]

Retention: we keep account, tax, billing and security records as needed for the service, lawful recordkeeping and disputes. Customer content follows the retention and deletion schedule for the product or order. Deleted data may remain in backups until they rotate. [Product retention schedules to be confirmed.]

Your requests: you can ask to access, correct or delete information Novu Labs controls. We will verify your identity. If a school or other customer controls your records, we will direct your request to them and help where appropriate. Submit a request at /privacy-request or email {op['privacyEmail']}."""),
        'refund': ('Cancellation and Refund Policy', """Cancellation: owners can cancel from Billing in the portal, or by contacting support with the organization, product, account email and invoice or transaction reference. You do not need to give a reason. We confirm the effective date. Cancelling before the renewal date stops future renewal charges, and access continues through the paid period unless your order or the law says otherwise. Please export your data before access ends.

Refunds of the initial subscription: request within 7 calendar days of your first payment, with the transaction reference, date, product, account email and a description. We review failed activation, duplicate charges, incorrect amounts, verified unauthorized transactions, and material service faults attributable to Novu Labs that prevented reasonable use and were not fixed within a reasonable time. Not using a working, activated service does not by itself qualify for a refund.

Renewals: we review a renewal charged after a valid, timely cancellation for reversal or refund, and other renewal claims involving billing errors, service failure or mandatory rights.

Setup, implementation, customization, training and white-label services follow their written order; partial refunds may reflect delivered and undelivered work.

Timelines: we aim to respond to complete requests within 7 working days and to initiate approved refunds within 14 working days after approval, to the original payment method or a verified lawful alternative.

This voluntary policy does not reduce any longer remedy or complaint period, or any other right, that applicable law gives you."""),
        'ai_notice': ('AI Features Notice', 'Optional AI features send the content you select to a third-party AI provider to generate a result. They are off until an administrator '
                      'enables them for your organization. AI output can be wrong, must be reviewed by a person before use, and is not legal, financial, educational or '
                      'other professional advice. [Provider, data handling and retention to be confirmed per feature.]'),
    }


# product, code, name, description, months, amount (paisa), setup fee, users, records, features — example pricing, to be confirmed.
PLANS = [
    ('digital_school', 'school-basic-monthly', 'Digital School Basic', 'Core school management for small schools.', 1, 450000, 0, 50, 5000,
     ['Student, guardian and staff records', 'Attendance and results', 'Fees and communications', 'Data export']),
    ('digital_school', 'school-standard-annual', 'Digital School Standard', 'For growing schools, billed annually.', 12, 4500000, 1500000, 200, 50000,
     ['Everything in Basic', 'Onboarding session', 'Priority support']),
    ('legal', 'legal-practice-monthly', 'Legal Practice', 'Clients, matters, deadlines and billing for law practices.', 1, 900000, 0, 20, 20000,
     ['Client and matter records', 'Deadline tracking', 'Billing entries', 'Data export']),
    ('finance', 'finance-business-monthly', 'Finance Business', 'Invoices, transactions and accounting records.', 1, 750000, 0, 15, 20000,
     ['Counterparties and invoices', 'Chart of accounts', 'Transactions and reports', 'Data export']),
]

INTEGRATIONS = [
    ('safepay', 'Safepay', 'payment', 'Safepay', 'Card and wallet payments on Safepay’s hosted checkout.', 'https://getsafepay.com', 'Available for subscription billing', False, None),
    ('bank_transfer', 'Bank transfer', 'bank', None, 'Pay invoices by bank transfer; finance staff reconcile the reference.', None, 'Available', False, None),
    ('sms', 'SMS notifications', 'messaging', '[Provider to be confirmed]', 'Send announcements and alerts to guardians and staff by SMS.', None, 'Planned — availability per order', True, None),
    ('whatsapp', 'WhatsApp messaging', 'messaging', 'WhatsApp Business Platform', 'Send school updates through WhatsApp.', 'https://www.whatsapp.com/legal/business-terms', 'Planned — availability per order', True, None),
    ('fbr', 'FBR / government systems', 'government', 'Government of Pakistan', 'Tax and regulatory integrations where offered.', None, 'Only where stated in your order', True, None),
    ('ai_assist', 'AI assistant', 'ai', '[Provider to be confirmed]', 'Optional drafting and summarisation help. Sends the content you select to an AI provider.', None, 'Optional — off by default', True, 'ai_notice'),
]

# Pakistan federal holidays for working-day targets. Religious holiday dates are estimates; confirm each year in the staff console.
HOLIDAYS = [
    ('2026-02-05', 'Kashmir Solidarity Day'), ('2026-03-20', 'Eid ul-Fitr (est.)'), ('2026-03-23', 'Pakistan Day'), ('2026-05-01', 'Labour Day'),
    ('2026-05-27', 'Eid ul-Adha (est.)'), ('2026-05-28', 'Eid ul-Adha / Youm-e-Takbeer (est.)'), ('2026-06-25', 'Ashura (est.)'),
    ('2026-08-14', 'Independence Day'), ('2026-08-25', 'Eid Milad-un-Nabi (est.)'), ('2026-11-09', 'Iqbal Day'), ('2026-12-25', 'Quaid-e-Azam Day'),
    ('2027-02-05', 'Kashmir Solidarity Day'), ('2027-03-23', 'Pakistan Day'), ('2027-05-01', 'Labour Day'), ('2027-08-14', 'Independence Day'),
]


def seed(staff_email=None, staff_password=None):
    """Idempotent: does nothing once products exist. Returns the created staff credentials, if any."""
    if Product.objects.exists():
        return None
    at = now()
    with transaction.atomic():
        products = {code: Product.objects.create(code=code, name=p['name']) for code, p in PRODUCTS.items()}
        for product, code, name, description, months, amount, setup, users, records, features in PLANS:
            plan = Plan.objects.create(product=products[product], code=code, name=name, description=description)
            PlanPrice.objects.create(plan=plan, version=1, currency='PKR', amount=amount, interval_months=months, setup_fee=setup, tax_rate_bp=1600,
                                     tax_label='Sales tax on services [rate to be confirmed]', user_limit=users, record_limit=records, features=features,
                                     support_commitment='Email support, business days', effective_from=at)
        for policy_type, (title, body) in _policies(settings.NOVU['OPERATOR']).items():
            PolicyDocument.objects.create(type=policy_type, version='1.0', title=title, body=body, effective_date=at.date(), status='published', published_at=at)
        for code, name, category, provider, description, terms_url, availability, sends, notice in INTEGRATIONS:
            Integration.objects.create(code=code, name=name, category=category, provider=provider, description=description, terms_url=terms_url,
                                       availability=availability, sends_customer_content=sends, notice_policy_type=notice)
        for day, name in HOLIDAYS:
            Holiday.objects.create(date=dt.date.fromisoformat(day), name=name)
        email = staff_email or 'admin@novulabs.local'
        password = staff_password or f'Novu-{secrets.token_urlsafe(9)}'
        User.objects.create_user(email, 'Platform Admin', password, staff_role='platform_admin')
    return {'email': email, 'password': password}
