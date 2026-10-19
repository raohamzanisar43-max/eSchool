"""Data export (FR-22) and retention/deletion (FR-23, PR-09)."""
import base64
import datetime as dt
import json

from django.conf import settings
from django.core.files.base import ContentFile
from django.db.models import Max, Q

from ..api import jsonable, now
from ..audit import audit
from ..models import DeletionRun, ExportJob, LegalHold, Organization, Record, RetentionSchedule, StoredFile, Subscription
from ..products import PRODUCTS, PROTECTED_CLASSES
from .billing import ACCESS_STATUSES, system_ctx


def export_organization(ctx, org_id):
    """Full organization export (records + files) as one JSON bundle."""
    org = Organization.objects.get(id=org_id)
    records = {}
    for row in Record.objects.filter(organization_id=org_id).order_by('product_code', 'type', 'created_at'):
        records.setdefault(row.product_code, {}).setdefault(row.type, []).append(
            {'id': str(row.id), **row.data, 'created_at': jsonable(row.created_at), 'updated_at': jsonable(row.updated_at)})
    files = []
    for f in StoredFile.objects.filter(organization_id=org_id):
        try:
            with f.file.open('rb') as fh:
                content = base64.b64encode(fh.read()).decode()
        except FileNotFoundError:
            content = None
        files.append({'id': str(f.id), 'product': f.product_code, 'name': f.name, 'mime': f.mime, 'size': f.size, 'created_at': jsonable(f.created_at), 'base64': content})
    bundle = {
        'format': 'novu-labs-export/1', 'exported_at': jsonable(now()),
        'organization': {'id': str(org.id), 'legal_name': org.legal_name, 'org_type': org.org_type, 'created_at': jsonable(org.created_at)},
        'record_definitions': {code: {t: [x['key'] for x in d['fields']] for t, d in p['records'].items()} for code, p in PRODUCTS.items()},
        'records': records, 'files': files,
    }
    job = ExportJob(organization_id=org_id, requested_by=ctx.user, status='ready', expires_at=now() + dt.timedelta(days=settings.NOVU['EXPORT_LINK_DAYS']))
    job.file.save(f'{org_id}.json', ContentFile(json.dumps(bundle, indent=2).encode()), save=False)
    job.save()
    audit(ctx, 'data.exported', org_id, 'export_job', job.id,
          {'records': sum(len(v) for p in records.values() for v in p.values()), 'files': len(files)})
    return job


def run_retention(ctx=None, at=None):
    """Deletes only record classes with a confirmed schedule, never under a legal hold, never protected classes."""
    ctx = ctx or system_ctx()
    at = at or now()
    results = []
    for schedule in RetentionSchedule.objects.filter(confirmed=True, action='delete', retain_days__isnull=False):
        if schedule.record_class in PROTECTED_CLASSES:
            continue
        subs = Subscription.objects.filter(product__code=schedule.product_code)
        if schedule.organization_id:
            subs = subs.filter(organization_id=schedule.organization_id)
        live = set(subs.filter(status__in=ACCESS_STATUSES).values_list('organization_id', flat=True))
        for row in subs.exclude(organization_id__in=live).values('organization_id').annotate(ended=Max('ended_at')):
            org_id, ended = row['organization_id'], row['ended']
            if not ended or ended + dt.timedelta(days=schedule.retain_days) > at:
                continue
            # An organization-specific schedule overrides the product default for that organization.
            if not schedule.organization_id and RetentionSchedule.objects.filter(confirmed=True, organization_id=org_id, product_code=schedule.product_code,
                                                                                 record_class=schedule.record_class).exists():
                continue
            if LegalHold.objects.filter(Q(scope='all') | Q(scope=schedule.record_class), organization_id=org_id, released_at__isnull=True).exists():
                continue
            if schedule.record_class == 'file':
                deleted = 0
                for f in StoredFile.objects.filter(organization_id=org_id, product_code=schedule.product_code):
                    f.file.delete(save=False)
                    f.delete()
                    deleted += 1
            else:
                deleted, _ = Record.objects.filter(organization_id=org_id, product_code=schedule.product_code, type=schedule.record_class).delete()
            if not deleted:
                continue
            DeletionRun.objects.create(organization_id=org_id, schedule=schedule, record_class=schedule.record_class, deleted_count=deleted, ran_at=at)
            audit(ctx, 'retention.deleted', org_id, 'retention_schedule', schedule.id, {'record_class': schedule.record_class, 'deleted': deleted})
            results.append({'organization_id': str(org_id), 'record_class': schedule.record_class, 'deleted': deleted})
    for job in ExportJob.objects.filter(status='ready', expires_at__lte=at):
        if job.file:
            job.file.delete(save=False)
        job.status = 'expired'
        job.save()
    return results
