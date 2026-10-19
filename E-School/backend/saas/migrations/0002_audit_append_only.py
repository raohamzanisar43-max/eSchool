"""Database-level guard: the audit trail rejects UPDATE and DELETE even from raw SQL (FR-25, NFR-09)."""
from django.db import migrations

SQLITE = [
    "CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON saas_auditevent BEGIN SELECT RAISE(ABORT, 'audit_event is append-only'); END;",
    "CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON saas_auditevent BEGIN SELECT RAISE(ABORT, 'audit_event is append-only'); END;",
]
POSTGRES = [
    """CREATE OR REPLACE FUNCTION saas_audit_append_only() RETURNS trigger AS $$
       BEGIN RAISE EXCEPTION 'audit_event is append-only'; END; $$ LANGUAGE plpgsql;""",
    'CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE ON saas_auditevent FOR EACH ROW EXECUTE FUNCTION saas_audit_append_only();',
]


def install(apps, schema_editor):
    statements = {'sqlite': SQLITE, 'postgresql': POSTGRES}.get(schema_editor.connection.vendor, [])
    for sql in statements:
        schema_editor.execute(sql)


def remove(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    if vendor == 'sqlite':
        schema_editor.execute('DROP TRIGGER IF EXISTS audit_no_update;')
        schema_editor.execute('DROP TRIGGER IF EXISTS audit_no_delete;')
    elif vendor == 'postgresql':
        schema_editor.execute('DROP TRIGGER IF EXISTS audit_append_only ON saas_auditevent;')


class Migration(migrations.Migration):
    dependencies = [('saas', '0001_initial')]
    operations = [migrations.RunPython(install, remove)]
