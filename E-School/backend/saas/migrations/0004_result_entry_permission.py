from django.db import migrations


def add_results_permission(apps, schema_editor):
    OrgRole = apps.get_model('saas', 'OrgRole')
    names = ['Owner', 'Administrator', 'Member', 'Employee / Teacher']
    for role in OrgRole.objects.filter(name__in=names):
        role.permissions = sorted(set(role.permissions or []) | {'results.manage'})
        role.save(update_fields=['permissions'])


class Migration(migrations.Migration):
    dependencies = [('saas', '0003_school_portal_roles')]
    operations = [migrations.RunPython(add_results_permission, migrations.RunPython.noop)]
