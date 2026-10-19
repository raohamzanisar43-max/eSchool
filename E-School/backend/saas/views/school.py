"""School-specific batch operations on the tenant-scoped Digital School records."""
import csv
import datetime as dt
import io
import secrets

from django.db import transaction
from django.utils import timezone

from ..api import HttpError, fail, validate
from ..audit import audit
from ..models import Record, Subscription
from ..permissions import require_org
from ..products import PRODUCTS
from ..services.billing import ACCESS_STATUSES, has_access, system_ctx
from ..urls_registry import router


def _record_data(org_id, record_type):
    return list(Record.objects.filter(organization_id=org_id, product_code='digital_school', type=record_type).order_by('-created_at'))


@router.post('/api/portal/students/import')
def import_students(ctx):
    org_id = require_org(ctx, 'students.manage').org_id
    if not has_access(org_id, 'digital_school'):
        fail(402, 'An active Digital School subscription is required to import student records.')
    body = validate(ctx.body, {'csv': 'string!'})
    if len(body['csv'].encode('utf-8')) > 2 * 1024 * 1024:
        fail(413, 'CSV files must be 2 MB or smaller.')
    reader = csv.DictReader(io.StringIO(body['csv'].lstrip('\ufeff'), newline=''))
    if not reader.fieldnames or not {'name', 'admission_no'}.issubset({h.strip() for h in reader.fieldnames if h}):
        fail(422, 'CSV headers must include name and admission_no.')
    headers = {h.strip(): h for h in reader.fieldnames if h}
    from .portal import clean_record
    definition = PRODUCTS['digital_school']['records']['student']
    existing = {str(row.data.get('admission_no', '')).strip().lower() for row in _record_data(org_id, 'student')}
    created, errors = 0, []
    record_limit = None
    order = (Subscription.objects.filter(organization_id=org_id, product__code='digital_school', status__in=ACCESS_STATUSES)
             .select_related('order').first())
    if order:
        record_limit = order.order.limits.get('records')
    for line_number, source in enumerate(reader, start=2):
        if len(errors) >= 200:
            errors.append({'row': line_number, 'message': 'Import stopped after 200 row errors.'})
            break
        data = {key: source.get(source_header, '') for key, source_header in headers.items()}
        admission_no = str(data.get('admission_no', '')).strip().lower()
        if not admission_no:
            errors.append({'row': line_number, 'message': 'Admission number is required.'})
            continue
        if admission_no in existing:
            errors.append({'row': line_number, 'message': f"Admission number '{data.get('admission_no')}' already exists."})
            continue
        if record_limit and Record.objects.filter(organization_id=org_id, product_code='digital_school').count() + 1 > record_limit:
            errors.append({'row': line_number, 'message': f'The plan record limit of {record_limit} has been reached.'})
            break
        try:
            cleaned = clean_record(definition, data)
        except HttpError as error:
            errors.append({'row': line_number, 'message': error.message, 'fields': error.fields})
            continue
        Record.objects.create(organization_id=org_id, product_code='digital_school', type='student', data=cleaned, created_by=ctx.user)
        existing.add(admission_no)
        created += 1
    audit(ctx, 'students.csv_imported', org_id, 'student_import', context={'created': created, 'errors': len(errors)})
    return {'created': created, 'errors': errors}


@router.post('/api/portal/students/promote')
def promote_students(ctx):
    org_id = require_org(ctx, 'students.manage').org_id
    body = validate(ctx.body, {'from_class': 'string!', 'to_class': 'string!', 'academic_year': 'string!', 'from_academic_year': 'string', 'confirm': 'bool!'})
    if not has_access(org_id, 'digital_school'):
        fail(402, 'An active Digital School subscription is required to promote students.')
    if body['from_class'].casefold() == body['to_class'].casefold() and (not body['from_academic_year'] or body['from_academic_year'] == body['academic_year']):
        fail(422, 'Choose a different class or academic year.')
    if not body['confirm']:
        fail(422, 'Confirm the class-wide promotion before continuing.', {'confirm': 'Confirmation is required.'})
    selected = []
    for row in _record_data(org_id, 'student'):
        data = row.data
        if data.get('class') == body['from_class'] and data.get('status', 'enrolled') == 'enrolled' and (not body['from_academic_year'] or data.get('academic_year') == body['from_academic_year']):
            selected.append(row)
    with transaction.atomic():
        for row in selected:
            row.data = {**row.data, 'class': body['to_class'], 'academic_year': body['academic_year']}
            row.updated_at = timezone.now()
            row.save(update_fields=['data', 'updated_at'])
    audit(ctx, 'students.promoted', org_id, 'student_class', body['from_class'], {'to_class': body['to_class'], 'academic_year': body['academic_year'], 'count': len(selected)})
    return {'promoted': len(selected), 'from_class': body['from_class'], 'to_class': body['to_class'], 'academic_year': body['academic_year']}


def generate_challans(org_id, period, due_on=None, actor=None):
    try:
        month = dt.date.fromisoformat(f'{period}-01')
    except ValueError:
        fail(422, 'Period must use YYYY-MM format.', {'period': 'Enter a month such as 2026-09.'})
    structures = [row for row in _record_data(org_id, 'fee_structure') if row.data.get('frequency', 'monthly') == 'monthly']
    if not structures:
        return {'created': 0, 'skipped': 0, 'message': 'Add monthly fee groups and types first.'}
    students = [row for row in _record_data(org_id, 'student') if row.data.get('status', 'enrolled') == 'enrolled']
    discounts = _record_data(org_id, 'fee_discount')
    carry = _record_data(org_id, 'fee_carry_forward')
    existing = _record_data(org_id, 'fee')
    existing_keys = {(r.data.get('student_admission_no'), r.data.get('period'), r.data.get('fee_head')) for r in existing}
    created = skipped = 0
    maximum_day = (dt.date(month.year + (month.month == 12), 1 if month.month == 12 else month.month + 1, 1) - dt.timedelta(days=1)).day
    previous_month = month - dt.timedelta(days=1)
    previous_period = previous_month.strftime('%Y-%m')
    fees_by_student = {}
    for row in existing:
        data = row.data
        if data.get('period') == previous_period:
            fees_by_student.setdefault(data.get('student_admission_no'), []).append(data)
    for student in students:
        student_data = student.data
        admission_no = student_data.get('admission_no')
        class_name = student_data.get('class')
        fee_structures = [r.data for r in structures if r.data.get('class') == class_name]
        student_discounts = [r.data for r in discounts if r.data.get('student_admission_no') == admission_no]
        fixed_discount = sum(float(d.get('amount') or 0) for d in student_discounts)
        percentage_discount = min(100, sum(float(d.get('percentage') or 0) for d in student_discounts))
        subtotal = sum(float(item.get('amount') or 0) for item in fee_structures)
        discount_total = min(subtotal, fixed_discount + subtotal * percentage_discount / 100)
        for fee in fee_structures:
            head = fee.get('fee_head') or 'Fee'
            key = (admission_no, period, head)
            if key in existing_keys:
                skipped += 1
                continue
            base = float(fee.get('amount') or 0)
            portion = discount_total * base / subtotal if subtotal else 0
            amount = round(max(0, base - portion), 2)
            day = min(max(1, int(fee.get('due_day') or 10)), maximum_day)
            due = due_on or dt.date(month.year, month.month, day)
            Record.objects.create(organization_id=org_id, product_code='digital_school', type='fee', created_by=getattr(actor, 'user', None), data={
                'student_admission_no': admission_no, 'class': class_name, 'fee_group': fee.get('fee_group'), 'fee_head': head,
                'period': period, 'amount': amount, 'paid_amount': 0, 'status': 'unpaid', 'due_on': due.isoformat(),
                'challan_no': f'CH-{month:%y%m}-{secrets.token_hex(3).upper()}',
            })
            existing_keys.add(key)
            created += 1
        carry_key = (admission_no, period, 'Carry-forward')
        if carry_key not in existing_keys:
            carry_amount = sum(max(0, float(fee.get('amount') or 0) - float(fee.get('paid_amount') or (fee.get('amount') if fee.get('status') == 'paid' else 0)))
                               for fee in fees_by_student.get(admission_no, []) if fee.get('status') in ('unpaid', 'partial'))
            if not fees_by_student.get(admission_no):
                carry_amount += sum(float(row.data.get('amount') or 0) for row in carry
                                    if row.data.get('student_admission_no') == admission_no and row.data.get('from_period') == previous_period)
            if carry_amount:
                due = due_on or dt.date(month.year, month.month, min(10, maximum_day))
                Record.objects.create(organization_id=org_id, product_code='digital_school', type='fee', created_by=getattr(actor, 'user', None), data={
                    'student_admission_no': admission_no, 'class': class_name, 'fee_head': 'Carry-forward', 'period': period,
                    'amount': round(carry_amount, 2), 'paid_amount': 0, 'status': 'unpaid', 'due_on': due.isoformat(),
                    'challan_no': f'CH-{month:%y%m}-{secrets.token_hex(3).upper()}',
                })
                existing_keys.add(carry_key)
                created += 1
            else:
                skipped += 1
    return {'created': created, 'skipped': skipped, 'period': period}


@router.post('/api/portal/fees/generate-challans')
def generate_monthly_challans(ctx):
    org_id = require_org(ctx, 'fees.manage').org_id
    if not has_access(org_id, 'digital_school'):
        fail(402, 'An active Digital School subscription is required to generate challans.')
    body = validate(ctx.body, {'period': 'string!', 'due_on': 'date'})
    result = generate_challans(org_id, body['period'], body['due_on'], ctx)
    audit(ctx, 'school.challans_generated', org_id, 'fee_challan', body['period'], result)
    return result


def run_monthly_challans():
    period = timezone.localdate().strftime('%Y-%m')
    org_ids = Subscription.objects.filter(product__code='digital_school', status__in=ACCESS_STATUSES).values_list('organization_id', flat=True).distinct()
    actor = system_ctx()
    results = []
    for org_id in org_ids.iterator():
        result = generate_challans(org_id, period, actor=actor)
        if result.get('created'):
            audit(actor, 'school.challans_auto_generated', org_id, 'fee_challan', period, result)
        results.append({'organization_id': str(org_id), **result})
    return results
