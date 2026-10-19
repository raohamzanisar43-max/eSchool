"""Role-scoped school dashboards. Every lookup is scoped to the signed-in organization."""
import datetime as dt
import hashlib

from django.core.cache import cache
from django.utils import timezone

from ..api import fail, iso
from ..models import Membership, Record, Subscription
from ..permissions import require_org
from ..services.billing import has_access
from ..urls_registry import router


def rows(org_id, record_type):
    return list(Record.objects.filter(organization_id=org_id, product_code='digital_school', type=record_type)
                .order_by('-created_at').values('id', 'data', 'created_at'))


def _date(value):
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _public(row):
    return {'id': str(row['id']), **row['data'], 'created_at': iso(row['created_at'])}


def _sum(rows_, field='amount'):
    return sum(float(row.get('data', row).get(field) or 0) for row in rows_)


def admin_dashboard(ctx, access):
    org_id = access.org_id
    school_access = has_access(org_id, 'digital_school')
    today = timezone.localdate()
    today_text = today.isoformat()
    students = rows(org_id, 'student') if school_access and access.can('students.read') else []
    staff = rows(org_id, 'staff') if school_access and access.can('students.read') else []
    classes = rows(org_id, 'class') if school_access and access.can('academics.read') else []
    active_students = [r for r in students if r['data'].get('status', 'enrolled') == 'enrolled']
    attendance = rows(org_id, 'attendance') if school_access and access.can('attendance.read') else []
    todays_attendance = [r for r in attendance if r['data'].get('date') == today_text]
    attendance_by_class = {}
    for row in todays_attendance:
        class_name = row['data'].get('class') or 'Unassigned'
        group = attendance_by_class.setdefault(class_name, {'class': class_name, 'present': 0, 'absent': 0, 'late': 0, 'leave': 0, 'total': 0})
        status = row['data'].get('status')
        if status in group:
            group[status] += 1
        group['total'] += 1

    fee_rows = rows(org_id, 'fee') if school_access and access.can('fees.read') else []
    paid_today = []
    paid_month = []
    outstanding = []
    defaulters = []
    for row in fee_rows:
        data = row['data']
        if data.get('paid_amount') is not None:
            paid_amount = float(data['paid_amount'])
        else:
            paid_amount = float(data.get('amount') or 0) if data.get('status') == 'paid' else 0
        amount = float(data.get('amount') or 0)
        paid_on = data.get('paid_on')
        if paid_amount and paid_on == today_text:
            paid_today.append(paid_amount)
        if paid_amount and _date(paid_on) and _date(paid_on).year == today.year and _date(paid_on).month == today.month:
            paid_month.append(paid_amount)
        balance = max(0, amount - paid_amount)
        if balance:
            item = {'id': str(row['id']), **data, 'balance': balance}
            outstanding.append(item)
            due_on = _date(data.get('due_on'))
            if due_on and due_on < today and data.get('status') in ('unpaid', 'partial'):
                defaulters.append(item)

    exams = rows(org_id, 'exam') if school_access and access.can('exams.read') else []
    upcoming_exams = []
    active_exams = []
    for row in exams:
        data = row['data']
        starts, ends = _date(data.get('starts_on')), _date(data.get('ends_on'))
        if starts and starts <= today and (not ends or ends >= today):
            active_exams.append({'id': str(row['id']), **data})
        elif starts and starts > today:
            upcoming_exams.append({'id': str(row['id']), **data})
    upcoming_exams.sort(key=lambda exam: exam.get('starts_on') or '')

    accounts = rows(org_id, 'account') if school_access and access.can('finance.read') else []
    current_month_accounts = [r for r in accounts if (_date(r['data'].get('date')) and _date(r['data'].get('date')).year == today.year and _date(r['data'].get('date')).month == today.month)]
    income = sum(float(r['data'].get('amount') or 0) for r in current_month_accounts if r['data'].get('entry_type') == 'income')
    expenses = sum(float(r['data'].get('amount') or 0) for r in current_month_accounts if r['data'].get('entry_type') == 'expense')

    messages = rows(org_id, 'communication') if school_access and access.can('communications.read') else []
    events = rows(org_id, 'event') if school_access and access.can('communications.read') else []
    upcoming_events = [dict({'id': str(r['id'])}, **r['data']) for r in events if _date(r['data'].get('starts_on')) and _date(r['data'].get('starts_on')) >= today]
    upcoming_events.sort(key=lambda event: event.get('starts_on') or '')

    sub = (Subscription.objects.filter(organization_id=org_id, product__code='digital_school', status__in=Subscription.ACCESS_STATUSES)
           .select_related('product', 'order', 'order__plan_price', 'order__plan_price__plan').order_by('-activated_at').first())
    user_limit = (sub.order.limits or {}).get('users') or sub.order.seats if sub else None
    usage = Membership.objects.filter(organization_id=org_id, status='active').count()
    return {
        'role': 'admin',
        'organization': access.membership['legal_name'],
        'date': today_text,
        'permissions': access.membership['permissions'],
        'counts': {
            'students': len(active_students) if school_access and access.can('students.read') else None,
            'staff': len(staff) if school_access and access.can('students.read') else None,
            'classes': len(classes) if school_access and access.can('academics.read') else None,
        },
        'attendance': {'today': len(todays_attendance), 'by_class': list(attendance_by_class.values())} if school_access and access.can('attendance.read') else None,
        'fees': {
            'collected_today': sum(paid_today), 'collected_month': sum(paid_month),
            'outstanding': sum(item['balance'] for item in outstanding),
            'defaulters_count': len(defaulters), 'defaulters': defaulters[:20],
        } if school_access and access.can('fees.read') else None,
        'exams': {'active': active_exams, 'upcoming': upcoming_exams[:10]} if school_access and access.can('exams.read') else None,
        'finance': {'income_month': income, 'expenses_month': expenses} if school_access and access.can('finance.read') else None,
        'announcements': [_public(row) for row in messages[:5] if (row['data'].get('audience') or '').lower() not in {'internal', 'staff only'}] if school_access and access.can('communications.read') else None,
        'events': upcoming_events[:10] if school_access and access.can('communications.read') else None,
        'transport': None,
        'subscription': ({
            'plan': sub.order.plan_price.plan.name if sub.order.plan_price_id else sub.product.name,
            'status': sub.status, 'user_usage': usage, 'user_limit': user_limit,
            'next_renewal': iso(sub.current_period_end), 'can_cancel': access.can('subscription.cancel'),
            'can_request_refund': access.can('refunds.request'), 'can_export': access.can('export.run'),
        } if sub and access.can('billing.view') else None),
        'quick_actions': {
            'add_student': school_access and access.can('students.manage'), 'collect_fees': school_access and access.can('fees.manage'),
            'mark_attendance': school_access and access.can('attendance.manage'), 'send_announcement': school_access and access.can('communications.manage'),
            'students_promote': school_access and access.can('students.manage'),
        },
    }


def employee_dashboard(ctx, access):
    org_id = access.org_id
    today = timezone.localdate()
    name = ctx.user.name
    email = ctx.user.email.lower()
    staff = next((r['data'] for r in rows(org_id, 'staff') if (r['data'].get('email') or '').lower() == email), None) if access.can('students.read') else None
    assigned = {r['data'].get('class') for r in rows(org_id, 'timetable') if (r['data'].get('teacher') or '').lower() in {name.lower(), email}} if access.can('academics.read') else set()
    timetable = [r for r in rows(org_id, 'timetable') if r['data'].get('weekday') == today.strftime('%A') and (r['data'].get('teacher') or '').lower() in {name.lower(), email}] if access.can('academics.read') else []
    homework = [r for r in rows(org_id, 'homework') if r['data'].get('class') in assigned] if access.can('academics.read') else []
    student_classes = {r['data'].get('admission_no'): r['data'].get('class') for r in rows(org_id, 'student')} if assigned else {}
    pending_marks = [r for r in rows(org_id, 'result') if student_classes.get(r['data'].get('student_admission_no')) in assigned and r['data'].get('marks') in (None, '')] if access.can('results.manage') else []
    payslips = [r for r in rows(org_id, 'salary') if (r['data'].get('employee') or '').lower() in {name.lower(), email}] if access.can('payroll.read') else []
    return {
        'role': 'employee', 'organization': access.membership['legal_name'], 'date': today.isoformat(),
        'staff_profile': staff, 'assigned_classes': sorted(c for c in assigned if c),
        'timetable': timetable if access.can('academics.read') else None,
        'homework': homework[:10] if access.can('academics.read') else None,
        'pending_marks': pending_marks[:10] if access.can('results.manage') else None,
        'payslips': payslips[:10] if access.can('payroll.read') else None,
        'attendance_action': access.can('attendance.manage'),
        'homework_action': access.can('academics.manage'),
        'results_action': access.can('results.manage'),
    }


def _student_record(org_id, email):
    return next((r for r in rows(org_id, 'student') if (r['data'].get('email') or '').lower() == email.lower()), None)


def _student_dashboard(org_id, student):
    admission_no = student['data'].get('admission_no')
    records = lambda kind: rows(org_id, kind)
    attendance = [r for r in records('attendance') if r['data'].get('student_admission_no') == admission_no]
    fees = [r for r in records('fee') if r['data'].get('student_admission_no') == admission_no]
    results = [r for r in records('result') if r['data'].get('student_admission_no') == admission_no and r['data'].get('publication_status') == 'published']
    homework = [r for r in records('homework') if r['data'].get('class') == student['data'].get('class')]
    exams = [r for r in records('exam') if r['data'].get('class') in (None, '', student['data'].get('class'))
             and (_date(r['data'].get('ends_on')) is None or _date(r['data'].get('ends_on')) >= timezone.localdate())]
    today = timezone.localdate()
    recent_attendance = [r for r in attendance if _date(r['data'].get('date')) and _date(r['data'].get('date')) >= today - dt.timedelta(days=30)]
    return {
        'student': {'id': str(student['id']), **student['data']},
        'attendance': {'present': sum(r['data'].get('status') == 'present' for r in recent_attendance), 'absent': sum(r['data'].get('status') == 'absent' for r in recent_attendance), 'late': sum(r['data'].get('status') == 'late' for r in recent_attendance)},
        'fees': [_public(r) for r in fees], 'results': [_public(r) for r in results[:10]],
        'homework': [_public(r) for r in homework[:10]],
        'exams': [_public(r) for r in exams[:10]], 'notices': [_public(r) for r in records('communication') if (r['data'].get('audience') or '').lower() in {'all', 'students', 'student', 'guardians', 'families', ''}][:10],
    }


def student_dashboard(ctx, access):
    student = _student_record(access.org_id, ctx.user.email)
    if not student:
        return {'role': 'student', 'student': None, 'message': 'Your school has not linked this account to a student record yet.'}
    return {'role': 'student', **_student_dashboard(access.org_id, student)}


def guardian_dashboard(ctx, access):
    children_links = [r for r in rows(access.org_id, 'guardian') if (r['data'].get('email') or '').lower() == ctx.user.email.lower()]
    admissions = {r['data'].get('student_admission_no') for r in children_links}
    children = [r for r in rows(access.org_id, 'student') if r['data'].get('admission_no') in admissions]
    selected = ctx.query.get('child')
    if selected:
        children = [r for r in children if r['data'].get('admission_no') == selected]
        if not children:
            fail(404, 'That student is not linked to your guardian account.')
    return {'role': 'guardian', 'children': [{'admission_no': r['data'].get('admission_no'), 'name': r['data'].get('name'), 'class': r['data'].get('class')} for r in children],
            'selected_child': _student_dashboard(access.org_id, children[0]) if children else None}


@router.get('/api/v1/dashboard/<str:role>/')
def dashboard(ctx):
    access = require_org(ctx, allow_restricted=True)
    requested = ctx.params['role']
    if requested not in {'admin', 'employee', 'student', 'guardian'} or requested != access.membership.get('portal_role'):
        fail(403, 'This dashboard is not available for the selected account role.')
    if requested != 'admin' and not has_access(access.org_id, 'digital_school'):
        fail(402, 'An active Digital School subscription is required to open this dashboard.')
    permission_hash = hashlib.sha256(','.join(sorted(access.membership['permissions'])).encode()).hexdigest()[:12]
    cache_key = f"school-dashboard:{access.org_id}:{ctx.user.id}:{requested}:{permission_hash}"
    if requested == 'guardian' and ctx.query.get('child'):
        cache_key += f":{ctx.query['child']}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    if requested == 'admin':
        if not access.can('records.read'):
            fail(403, 'Your role does not allow access to the school dashboard.')
        result = admin_dashboard(ctx, access)
    elif requested == 'employee':
        if not access.can('records.read'):
            fail(403, 'Your role does not allow access to the employee dashboard.')
        result = employee_dashboard(ctx, access)
    else:
        required = f'{requested}.dashboard'
        if not access.can(required):
            fail(403, 'Your role does not allow access to this dashboard.')
        result = student_dashboard(ctx, access) if requested == 'student' else guardian_dashboard(ctx, access)
    cache.set(cache_key, result, 20)
    return result
