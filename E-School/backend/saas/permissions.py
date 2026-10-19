"""Customer roles (FR-05) and least-privilege staff roles (NFR-02)."""
from .api import fail, now
from .models import Membership, OrgRole, StaffAccessGrant

ORG_PERMISSIONS = {
    'org.manage': 'Edit organization details and contacts',
    'members.manage': 'Invite users and assign roles',
    'billing.view': 'View orders, invoices and payments',
    'billing.manage': 'Place orders and pay invoices',
    'subscription.cancel': 'Cancel subscriptions',
    'refunds.request': 'Submit refund requests',
    'records.read': 'View customer records',
    'records.write': 'Create and edit customer records',
    'records.delete': 'Delete customer records',
    'export.run': 'Export organization data',
    'integrations.manage': 'Enable integrations and AI features',
    'privacy.manage': 'Handle privacy requests routed to the organization',
    'tickets.create': 'Contact support and report incidents',
    'student.dashboard': 'View the signed-in student’s school dashboard',
    'guardian.dashboard': 'View linked children’s school dashboards',
    'students.read': 'View student and guardian records',
    'students.manage': 'Add and update student and guardian records',
    'attendance.read': 'View attendance records',
    'attendance.manage': 'Record and update attendance',
    'fees.read': 'View fee structures, statements and balances',
    'fees.manage': 'Manage fee structures, challans and collections',
    'academics.read': 'View classes, subjects and timetables',
    'academics.manage': 'Manage classes, subjects and timetables',
    'exams.read': 'View exams, tests and results',
    'exams.manage': 'Manage exams, tests and results',
    'results.manage': 'Enter and update student results',
    'finance.read': 'View school income and expense records',
    'finance.manage': 'Manage school income and expense records',
    'communications.read': 'View school announcements and communications',
    'communications.manage': 'Create school announcements and communications',
    'reports.read': 'View school reports and certificates',
    'payroll.read': 'View school payroll records',
    'payroll.manage': 'Manage school payroll records',
}

DEFAULT_ROLES = {
    'Owner': list(ORG_PERMISSIONS),
    'Administrator': [p for p in ORG_PERMISSIONS if p not in ('billing.manage', 'subscription.cancel', 'refunds.request')],
    'Member': ['records.read', 'records.write', 'students.read', 'students.manage', 'attendance.read', 'attendance.manage', 'fees.read', 'fees.manage', 'academics.read', 'academics.manage', 'exams.read', 'exams.manage', 'results.manage', 'finance.read', 'finance.manage', 'communications.read', 'communications.manage', 'reports.read', 'tickets.create'],
    'Viewer': ['records.read', 'students.read', 'attendance.read', 'fees.read', 'academics.read', 'exams.read', 'finance.read', 'communications.read', 'reports.read'],
    'Employee / Teacher': ['records.read', 'records.write', 'students.read', 'attendance.read', 'attendance.manage', 'academics.read', 'exams.read', 'results.manage', 'communications.read', 'tickets.create'],
    'Student': ['student.dashboard', 'tickets.create'],
    'Guardian': ['guardian.dashboard', 'tickets.create'],
}

# No staff role reads customer content without a time-boxed access grant.
STAFF_PERMISSIONS = {
    'support': ['console.view', 'tickets.manage', 'cancellations.manage', 'privacy.manage', 'grants.request', 'orgs.view'],
    'billing': ['console.view', 'orgs.view', 'payments.manage', 'refunds.manage', 'cancellations.manage', 'orders.manage'],
    'security': ['console.view', 'orgs.view', 'tickets.manage', 'abuse.manage', 'audit.read', 'grants.request', 'sessions.revoke'],
    'platform_admin': ['console.view', 'orgs.view', 'tickets.manage', 'cancellations.manage', 'privacy.manage', 'grants.request', 'payments.manage',
                       'refunds.manage', 'orders.manage', 'abuse.manage', 'audit.read', 'sessions.revoke', 'policies.manage', 'retention.manage',
                       'staff.manage', 'jobs.run'],
}


def memberships_for(user):
    return [{
        'organization_id': str(m.organization_id), 'role_id': str(m.role_id), 'role_name': m.role.name, 'permissions': m.role.permissions,
        'portal_role': portal_role(m.role.name),
        'legal_name': m.organization.legal_name, 'org_status': m.organization.status, 'restriction_level': m.organization.restriction_level,
    } for m in Membership.objects.filter(user=user, status='active').select_related('role', 'organization').order_by('created_at')]


def portal_role(role_name):
    role = ' '.join((role_name or '').strip().lower().replace('_', ' ').split())
    if role in {'owner', 'admin', 'administrator', 'school admin', 'school administrator'}:
        return 'admin'
    if role in {'employee', 'teacher', 'employee / teacher', 'staff', 'member', 'viewer'}:
        return 'employee'
    if role in {'student', 'learner'}:
        return 'student'
    if role in {'guardian', 'parent', 'parent/guardian'}:
        return 'guardian'
    return None


def require_user(ctx):
    if not ctx.user:
        fail(401, 'Please sign in.')
    return ctx.user


class OrgAccess:
    def __init__(self, membership):
        self.membership = membership
        self.org_id = membership['organization_id']

    def can(self, permission):
        return permission in self.membership['permissions']


def require_org(ctx, permission=None, allow_restricted=False):
    """Resolves the active organization from the X-Org-Id header and checks a permission."""
    require_user(ctx)
    memberships = memberships_for(ctx.user)
    wanted = ctx.request.headers.get('X-Org-Id')
    m = next((x for x in memberships if x['organization_id'] == wanted), None) if wanted else (memberships[0] if memberships else None)
    if not m:
        fail(403, 'You are not a member of this organization.')
    if m['org_status'] == 'restricted' and not allow_restricted:
        if not (m['restriction_level'] == 'read_only' and ctx.method == 'GET'):
            fail(423, 'This account has been restricted. Contact support for details.')
    if permission and permission not in m['permissions']:
        fail(403, 'Your role does not allow this action.')
    return OrgAccess(m)


def require_staff(ctx, permission=None):
    require_user(ctx)
    perms = STAFF_PERMISSIONS.get(ctx.user.staff_role)
    if not perms:
        fail(403, 'Staff access only.')
    if permission and permission not in perms:
        fail(403, 'Your staff role does not allow this action.')
    return perms


def active_grant(staff_user, organization):
    return StaffAccessGrant.objects.filter(staff_user=staff_user, organization_id=organization, revoked_at__isnull=True,
                                           expires_at__gt=now()).order_by('-created_at').first()


def create_org_roles(organization):
    return {name: OrgRole.objects.create(organization=organization, name=name, permissions=perms, system=True)
            for name, perms in DEFAULT_ROLES.items()}
