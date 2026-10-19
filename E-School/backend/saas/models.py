import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone


def uid():
    return models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)


def fk(model, null=False, related_name='+', on_delete=None):
    return models.ForeignKey(model, null=null, blank=null, related_name=related_name,
                             on_delete=on_delete or (models.SET_NULL if null else models.CASCADE))


# ---------- Identity and access (FR-04, FR-05) ----------
class UserManager(BaseUserManager):
    def get_by_natural_key(self, email):
        return self.get(email__iexact=email)

    def create_user(self, email, name, password=None, **extra):
        user = self.model(email=self.normalize_email(email).lower(), name=name, **extra)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, name, password=None, **extra):
        """`manage.py createsuperuser` creates a platform admin who signs in to the staff console (/console)."""
        extra['staff_role'] = 'platform_admin'
        return self.create_user(email, name, password, **extra)


class User(AbstractBaseUser):
    STAFF_ROLES = ['support', 'billing', 'security', 'platform_admin']
    id = uid()
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=200)
    staff_role = models.CharField(max_length=30, null=True, blank=True)
    status = models.CharField(max_length=20, default='active')
    sessions_revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = 'email'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = ['name']
    objects = UserManager()

    @property
    def is_active(self):
        return self.status == 'active'

    @property
    def is_staff(self):
        return self.is_active and self.staff_role == 'platform_admin'

    def has_perm(self, perm, obj=None):
        return self.is_staff

    def has_module_perms(self, app_label):
        return self.is_staff


class Organization(models.Model):
    id = uid()
    legal_name = models.CharField(max_length=300)
    org_type = models.CharField(max_length=30, default='school')
    status = models.CharField(max_length=20, default='active')
    restriction_level = models.CharField(max_length=20, null=True, blank=True)
    restricted_reason = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)


class OrgContact(models.Model):
    id = uid()
    organization = fk(Organization, related_name='contacts')
    kind = models.CharField(max_length=20)
    name = models.CharField(max_length=200, null=True, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=50, null=True, blank=True)


class OrgRole(models.Model):
    id = uid()
    organization = fk(Organization, related_name='roles')
    name = models.CharField(max_length=100)
    permissions = models.JSONField(default=list)
    system = models.BooleanField(default=False)


class Membership(models.Model):
    id = uid()
    user = fk(User, related_name='memberships')
    organization = fk(Organization, related_name='memberships')
    role = models.ForeignKey(OrgRole, on_delete=models.PROTECT, related_name='memberships')
    status = models.CharField(max_length=20, default='active')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [('user', 'organization')]


# ---------- Catalogue and policies (FR-01, FR-29) ----------
class Product(models.Model):
    id = uid()
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    status = models.CharField(max_length=20, default='active')


class Plan(models.Model):
    id = uid()
    product = fk(Product, related_name='plans')
    code = models.CharField(max_length=80, unique=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, default='active')


class PlanPrice(models.Model):
    id = uid()
    plan = fk(Plan, related_name='prices')
    version = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)
    amount = models.BigIntegerField()  # minor units
    interval_months = models.PositiveIntegerField()
    setup_fee = models.BigIntegerField(default=0)
    tax_rate_bp = models.PositiveIntegerField(default=0)
    tax_label = models.CharField(max_length=200, blank=True, default='')
    user_limit = models.PositiveIntegerField(null=True)
    record_limit = models.PositiveIntegerField(null=True)
    features = models.JSONField(default=list)
    support_commitment = models.CharField(max_length=300, blank=True, default='')
    active = models.BooleanField(default=True)
    effective_from = models.DateTimeField(default=timezone.now)


class PolicyDocument(models.Model):
    id = uid()
    type = models.CharField(max_length=30)
    version = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    body = models.TextField()
    effective_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, default='draft')
    material_change = models.BooleanField(default=False)
    summary_of_changes = models.TextField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [('type', 'version')]


class PolicyNotice(models.Model):
    id = uid()
    policy_document = fk(PolicyDocument)
    organization = fk(Organization)
    email = models.EmailField()
    sent_at = models.DateTimeField(default=timezone.now)


# ---------- Orders, subscriptions and billing (FR-01 – FR-07, FR-17) ----------
class Order(models.Model):
    id = uid()
    organization = fk(Organization, related_name='orders')
    product = fk(Product)
    plan_price = fk(PlanPrice, null=True)
    source = models.CharField(max_length=20, default='self_serve')
    seats = models.PositiveIntegerField(null=True, blank=True)
    term_months = models.PositiveIntegerField()
    currency = models.CharField(max_length=3)
    subtotal = models.BigIntegerField()
    tax = models.BigIntegerField()
    total = models.BigIntegerField()
    tax_rate_bp = models.PositiveIntegerField(default=0)
    auto_renew = models.BooleanField(default=False)
    renewal_period_months = models.PositiveIntegerField(null=True, blank=True)
    renewal_amount = models.BigIntegerField(null=True, blank=True)  # including tax
    support_commitment = models.TextField(null=True, blank=True)
    features = models.JSONField(default=list)
    limits = models.JSONField(default=dict)
    contract_ref = models.CharField(max_length=200, null=True, blank=True)
    supersedes_public_terms = models.BooleanField(default=False)
    governing_law = models.CharField(max_length=100, default='Pakistan')
    liability_terms = models.TextField(null=True, blank=True)
    sla_schedule_ref = models.CharField(max_length=200, null=True, blank=True)
    status = models.CharField(max_length=30)
    created_by = fk(User, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'saas_orders'


class OrderLine(models.Model):
    KINDS = ['subscription', 'setup', 'implementation', 'customization', 'training', 'white_label', 'upgrade']
    id = uid()
    order = fk(Order, related_name='lines')
    kind = models.CharField(max_length=30)
    description = models.CharField(max_length=300)
    amount = models.BigIntegerField()
    delivery_status = models.CharField(max_length=20, default='not_started')


class Acceptance(models.Model):
    id = uid()
    organization = fk(Organization)
    order = fk(Order, null=True)
    user = fk(User)
    policy_document = fk(PolicyDocument)
    accepted_at = models.DateTimeField(default=timezone.now)
    ip = models.CharField(max_length=64, null=True, blank=True)
    user_agent = models.CharField(max_length=300, null=True, blank=True)
    disclosure_snapshot = models.JSONField(null=True, blank=True)


class Subscription(models.Model):
    ACCESS_STATUSES = ['active', 'cancel_scheduled', 'past_due']
    id = uid()
    organization = fk(Organization, related_name='subscriptions')
    order = fk(Order)
    product = fk(Product)
    status = models.CharField(max_length=30)
    activated_at = models.DateTimeField(null=True)
    current_period_start = models.DateTimeField(null=True)
    current_period_end = models.DateTimeField(null=True)
    auto_renew = models.BooleanField(default=False)
    cancel_at = models.DateTimeField(null=True, blank=True)
    grace_until = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    activation_basis = models.CharField(max_length=300, null=True, blank=True)


class Invoice(models.Model):
    id = uid()
    organization = fk(Organization, related_name='invoices')
    order = fk(Order, null=True)
    subscription = fk(Subscription, null=True)
    number = models.CharField(max_length=30, unique=True)
    kind = models.CharField(max_length=20)
    period_start = models.DateTimeField(null=True, blank=True)
    period_end = models.DateTimeField(null=True, blank=True)
    currency = models.CharField(max_length=3)
    subtotal = models.BigIntegerField()
    tax = models.BigIntegerField()
    total = models.BigIntegerField()
    refunded = models.BigIntegerField(default=0)
    status = models.CharField(max_length=30)
    issued_at = models.DateTimeField(default=timezone.now)
    due_at = models.DateTimeField(null=True, blank=True)


class Payment(models.Model):
    id = uid()
    invoice = fk(Invoice, related_name='payments')
    organization = fk(Organization)
    method = models.CharField(max_length=30)
    status = models.CharField(max_length=30)
    amount = models.BigIntegerField()
    currency = models.CharField(max_length=3)
    reference = models.CharField(max_length=30, unique=True)
    gateway_ref = models.CharField(max_length=200, null=True, blank=True)
    bank_reference = models.CharField(max_length=200, null=True, blank=True)
    payer_name = models.CharField(max_length=200, null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    reconciled_by = fk(User, null=True)


class PaymentEvent(models.Model):
    id = uid()
    payment = fk(Payment, null=True)
    gateway = models.CharField(max_length=30)
    event_key = models.CharField(max_length=200, unique=True)
    payload = models.JSONField()
    received_at = models.DateTimeField(default=timezone.now)


class Cancellation(models.Model):
    id = uid()
    organization = fk(Organization, null=True)
    subscription = fk(Subscription, null=True)
    channel = models.CharField(max_length=20)
    organization_name = models.CharField(max_length=300, null=True, blank=True)
    product_code = models.CharField(max_length=40, null=True, blank=True)
    account_email = models.EmailField()
    invoice_ref = models.CharField(max_length=200, null=True, blank=True)
    reason = models.TextField(null=True, blank=True)  # optional by design (FR-09)
    requested_by = fk(User, null=True)
    submitted_at = models.DateTimeField(default=timezone.now)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    effective_date = models.DateTimeField(null=True, blank=True)
    renewal_stopped = models.BooleanField(default=False)
    status = models.CharField(max_length=20)
    staff_note = models.TextField(null=True, blank=True)
    processed_by = fk(User, null=True)
    processed_at = models.DateTimeField(null=True, blank=True)


class RefundCase(models.Model):
    id = uid()
    number = models.CharField(max_length=30, unique=True)
    organization = fk(Organization, null=True)
    payment = fk(Payment, null=True)
    kind = models.CharField(max_length=30)
    reason_code = models.CharField(max_length=40)
    description = models.TextField()
    account_email = models.EmailField()
    transaction_ref = models.CharField(max_length=200)
    transaction_date = models.DateField(null=True, blank=True)
    product_code = models.CharField(max_length=40, null=True, blank=True)
    within_voluntary_window = models.BooleanField(null=True)
    status = models.CharField(max_length=30)
    requested_at = models.DateTimeField(default=timezone.now)
    complete_at = models.DateTimeField(null=True, blank=True)
    response_due = models.DateTimeField(null=True, blank=True)
    decision = models.CharField(max_length=30, null=True, blank=True)
    decision_basis = models.CharField(max_length=40, null=True, blank=True)
    decision_rationale = models.TextField(null=True, blank=True)
    decided_by = fk(User, null=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    amount_approved = models.BigIntegerField(null=True, blank=True)
    terminate_subscription = models.BooleanField(default=False)
    initiation_due = models.DateTimeField(null=True, blank=True)
    refund_method = models.CharField(max_length=30, null=True, blank=True)
    initiated_at = models.DateTimeField(null=True, blank=True)
    provider_ref = models.CharField(max_length=200, null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    created_by = fk(User, null=True)


class RefundMessage(models.Model):
    id = uid()
    refund_case = fk(RefundCase, related_name='messages')
    author_type = models.CharField(max_length=20)
    author = fk(User, null=True)
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)


# ---------- Privacy, content, retention (FR-19 – FR-23) ----------
class PrivacyRequest(models.Model):
    id = uid()
    number = models.CharField(max_length=30, unique=True)
    requester_name = models.CharField(max_length=200)
    requester_email = models.EmailField()
    type = models.CharField(max_length=20)
    description = models.TextField()
    organization_name = models.CharField(max_length=300, null=True, blank=True)
    otp_hash = models.CharField(max_length=64, null=True, blank=True)
    otp_expires_at = models.DateTimeField(null=True, blank=True)
    verification_status = models.CharField(max_length=20, default='pending')
    verified_at = models.DateTimeField(null=True, blank=True)
    controller = models.CharField(max_length=20, null=True, blank=True)
    routed_organization = fk(Organization, null=True)
    routed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=30)
    response_summary = models.TextField(null=True, blank=True)
    customer_response = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)
    handled_by = fk(User, null=True)


class Record(models.Model):
    id = uid()
    organization = fk(Organization, related_name='records')
    product_code = models.CharField(max_length=40)
    type = models.CharField(max_length=40)
    data = models.JSONField()
    created_by = fk(User, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=['organization', 'product_code', 'type'])]


class StoredFile(models.Model):
    id = uid()
    organization = fk(Organization, related_name='files')
    product_code = models.CharField(max_length=40)
    name = models.CharField(max_length=255)
    mime = models.CharField(max_length=100)
    size = models.PositiveIntegerField()
    file = models.FileField(upload_to='files/')
    uploaded_by = fk(User, null=True)
    created_at = models.DateTimeField(default=timezone.now)


class ExportJob(models.Model):
    id = uid()
    organization = fk(Organization)
    requested_by = fk(User, null=True)
    status = models.CharField(max_length=20)
    file = models.FileField(upload_to='exports/', null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)


class RetentionSchedule(models.Model):
    id = uid()
    product_code = models.CharField(max_length=40)
    organization = fk(Organization, null=True)
    record_class = models.CharField(max_length=40)
    retain_days = models.PositiveIntegerField(null=True, blank=True)
    action = models.CharField(max_length=20, default='delete')
    after_event = models.CharField(max_length=30, default='subscription_end')
    confirmed = models.BooleanField(default=False)
    note = models.TextField(null=True, blank=True)
    created_by = fk(User, null=True)
    created_at = models.DateTimeField(default=timezone.now)


class LegalHold(models.Model):
    id = uid()
    organization = fk(Organization)
    scope = models.CharField(max_length=40)
    reason = models.TextField()
    placed_by = fk(User, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    released_at = models.DateTimeField(null=True, blank=True)
    released_by = fk(User, null=True)


class DeletionRun(models.Model):
    id = uid()
    organization = fk(Organization)
    schedule = fk(RetentionSchedule, null=True)
    record_class = models.CharField(max_length=40)
    deleted_count = models.PositiveIntegerField()
    ran_at = models.DateTimeField(default=timezone.now)


# ---------- Support, integrations, feedback (FR-24, FR-27, FR-28, FR-30) ----------
class Ticket(models.Model):
    id = uid()
    number = models.CharField(max_length=30, unique=True)
    organization = fk(Organization, null=True)
    created_by = fk(User, null=True)
    contact_email = models.EmailField(null=True, blank=True)
    kind = models.CharField(max_length=30)
    severity = models.CharField(max_length=20, default='normal')
    subject = models.CharField(max_length=300)
    status = models.CharField(max_length=30, default='open')
    assignee = fk(User, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)


class TicketMessage(models.Model):
    id = uid()
    ticket = fk(Ticket, related_name='messages')
    author_type = models.CharField(max_length=20)
    author = fk(User, null=True)
    body = models.TextField()
    internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)


class StaffAccessGrant(models.Model):
    id = uid()
    staff_user = fk(User)
    organization = fk(Organization)
    ticket = fk(Ticket, null=True)
    reason = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)


class Integration(models.Model):
    id = uid()
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=30)
    provider = models.CharField(max_length=200, null=True, blank=True)
    description = models.TextField(blank=True, default='')
    terms_url = models.URLField(null=True, blank=True)
    availability = models.CharField(max_length=200, blank=True, default='')
    sends_customer_content = models.BooleanField(default=False)
    notice_policy_type = models.CharField(max_length=30, null=True, blank=True)


class OrgIntegration(models.Model):
    organization = fk(Organization)
    integration = fk(Integration)
    enabled = models.BooleanField()
    changed_by = fk(User, null=True)
    acceptance = fk(Acceptance, null=True)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [('organization', 'integration')]


class Feedback(models.Model):
    """Kept apart from customer content: no links or attachments to records (FR-30)."""
    id = uid()
    organization = fk(Organization, null=True)
    user = fk(User, null=True)
    category = models.CharField(max_length=20)
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)


class EmailOutbox(models.Model):
    id = uid()
    to_email = models.EmailField()
    subject = models.CharField(max_length=300)
    body = models.TextField()
    organization = fk(Organization, null=True)
    template = models.CharField(max_length=60, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)


class Holiday(models.Model):
    date = models.DateField(primary_key=True)
    name = models.CharField(max_length=200)


class Counter(models.Model):
    name = models.CharField(max_length=40, primary_key=True)
    value = models.PositiveIntegerField(default=0)


# ---------- Audit trail (FR-25, NFR-09) ----------
class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError('audit_event is append-only')

    def delete(self):
        raise PermissionError('audit_event is append-only')


class AuditEvent(models.Model):
    """Append-only and hash-chained. The migration also installs database triggers that reject UPDATE/DELETE."""
    seq = models.BigAutoField(primary_key=True)
    at = models.DateTimeField()
    actor_type = models.CharField(max_length=20)
    actor_id = models.CharField(max_length=36, null=True)  # plain ids: the trail outlives the rows it refers to
    organization_id = models.CharField(max_length=36, null=True, db_index=True)
    event = models.CharField(max_length=80)
    target_type = models.CharField(max_length=60, null=True)
    target_id = models.CharField(max_length=80, null=True)
    ip = models.CharField(max_length=64, null=True)
    context = models.JSONField(null=True)
    prev_hash = models.CharField(max_length=64, null=True)
    hash = models.CharField(max_length=64)

    objects = AppendOnlyQuerySet.as_manager()

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError('audit_event is append-only')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError('audit_event is append-only')
