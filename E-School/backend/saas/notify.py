"""All customer notifications go through the outbox and Django's email backend."""
import logging

from django.conf import settings
from django.core.mail import send_mail

from .api import now
from .models import EmailOutbox, Membership, User

log = logging.getLogger('saas')


def send_email(to, subject, body, organization=None, template=None):
    op = settings.NOVU['OPERATOR']
    body = f"{body}\n\n—\n{op['legalName']} · {op['supportEmail']}\nThis notice does not limit any rights you have under applicable law."
    row = EmailOutbox.objects.create(to_email=to, subject=subject, body=body, organization_id=organization, template=template)
    try:
        send_mail(subject, body, None, [to])
        row.sent_at = now()
        row.save(update_fields=['sent_at'])
    except Exception:
        log.exception('Email delivery failed; message kept in outbox %s', row.id)


def org_emails(organization, permission='billing.view'):
    rows = Membership.objects.filter(organization_id=organization, status='active').select_related('user', 'role')
    return sorted({m.user.email for m in rows if permission in m.role.permissions})


def notify_org(organization, subject, body, permission='billing.view'):
    for to in org_emails(organization, permission):
        send_email(to, subject, body, organization=organization)


def notify_staff(role, subject, body):
    for email in User.objects.filter(staff_role__in=[role, 'platform_admin'], status='active').values_list('email', flat=True):
        send_email(email, subject, body)
