from django.db import migrations


SCHOOL_ROLES = {
    'Employee / Teacher': ['records.read', 'records.write', 'students.read', 'attendance.read', 'attendance.manage', 'academics.read', 'exams.read', 'communications.read', 'tickets.create'],
    'Student': ['student.dashboard', 'tickets.create'],
    'Guardian': ['guardian.dashboard', 'tickets.create'],
}

SCHOOL_ADMIN_PERMISSIONS = [
    'students.read', 'students.manage', 'attendance.read', 'attendance.manage', 'fees.read', 'fees.manage',
    'academics.read', 'academics.manage', 'exams.read', 'exams.manage', 'finance.read', 'finance.manage',
    'communications.read', 'communications.manage', 'reports.read', 'payroll.read', 'payroll.manage',
]

SCHOOL_READ_PERMISSIONS = [
    'students.read', 'attendance.read', 'fees.read', 'academics.read', 'exams.read',
    'finance.read', 'communications.read', 'reports.read',
]
SCHOOL_MEMBER_PERMISSIONS = SCHOOL_READ_PERMISSIONS + [
    'students.manage', 'attendance.manage', 'fees.manage', 'academics.manage',
    'exams.manage', 'finance.manage', 'communications.manage',
]


def add_roles(apps, schema_editor):
    Organization = apps.get_model('saas', 'Organization')
    OrgRole = apps.get_model('saas', 'OrgRole')
    for organization in Organization.objects.all().iterator():
        for role in OrgRole.objects.filter(organization_id=organization.pk, name__in=['Owner', 'Administrator']):
            role.permissions = sorted(set(role.permissions or []) | set(SCHOOL_ADMIN_PERMISSIONS))
            role.save(update_fields=['permissions'])
        for role in OrgRole.objects.filter(organization_id=organization.pk, name='Member'):
            role.permissions = sorted(set(role.permissions or []) | set(SCHOOL_MEMBER_PERMISSIONS))
            role.save(update_fields=['permissions'])
        for role in OrgRole.objects.filter(organization_id=organization.pk, name='Viewer'):
            role.permissions = sorted(set(role.permissions or []) | set(SCHOOL_READ_PERMISSIONS))
            role.save(update_fields=['permissions'])
        for name, permissions in SCHOOL_ROLES.items():
            OrgRole.objects.get_or_create(
                organization_id=organization.pk,
                name=name,
                defaults={'permissions': permissions, 'system': True},
            )


class Migration(migrations.Migration):
    dependencies = [('saas', '0002_audit_append_only')]

    operations = [migrations.RunPython(add_roles, migrations.RunPython.noop)]
