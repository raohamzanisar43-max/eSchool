"""FR-25 / NFR-09: append-only, hash-chained audit trail."""
import hashlib
import json

from django.db import transaction

from .api import iso, jsonable, now
from .models import AuditEvent


def _digest(prev, row):
    return hashlib.sha256(((prev or '') + json.dumps(row, sort_keys=True, separators=(',', ':'))).encode()).hexdigest()


def _row(at, actor_type, actor_id, organization_id, event, target_type, target_id, ip, context):
    return {'at': iso(at), 'actor_type': actor_type, 'actor_id': actor_id, 'organization_id': organization_id, 'event': event,
            'target_type': target_type, 'target_id': target_id, 'ip': ip, 'context': context}


def audit(ctx, event, organization=None, target_type=None, target_id=None, context=None):
    user = getattr(ctx, 'user', None)
    fields = {
        'at': now().replace(microsecond=now().microsecond // 1000 * 1000),  # millisecond precision round-trips through iso()
        'actor_type': ('staff' if user.staff_role else 'user') if user else (getattr(ctx, 'actor_type', None) or 'system'),
        'actor_id': str(user.id) if user else None,
        'organization_id': str(organization) if organization else None,
        'event': event,
        'target_type': target_type,
        'target_id': str(target_id) if target_id else None,
        'ip': getattr(ctx, 'ip', None),
        'context': jsonable(context) if context else None,
    }
    with transaction.atomic():
        prev = AuditEvent.objects.select_for_update().order_by('-seq').values_list('hash', flat=True).first()
        AuditEvent.objects.create(**fields, prev_hash=prev, hash=_digest(prev, _row(**fields)))


def verify_chain():
    prev = None
    count = 0
    for e in AuditEvent.objects.order_by('seq').iterator():
        row = _row(e.at, e.actor_type, e.actor_id, e.organization_id, e.event, e.target_type, e.target_id, e.ip, e.context)
        if e.prev_hash != prev or e.hash != _digest(prev, row):
            return {'valid': False, 'brokenAt': e.seq}
        prev = e.hash
        count += 1
    return {'valid': True, 'count': count}
