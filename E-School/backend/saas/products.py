"""FR-20: product-specific record types. Field types: text, longtext, date, number, email, phone, select.
Adding a product or record type here makes it available in the portal, exports and retention schedules."""


def f(key, label, kind="text", **extra):
    return {"key": key, "label": label, "type": kind, **extra}


PRODUCTS = {
    'digital_school': {
        'name': 'Digital School',
        'records': {
            'student': {'label': 'Students', 'fields': [
                f('name', 'Full name', required=True),
                f('admission_no', 'Admission no.', required=True),
                f('class', 'Class / section'),
                f('academic_year', 'Academic year'),
                f('date_of_birth', 'Date of birth', 'date'),
                f('email', 'Student portal email', 'email'),
                f('status', 'Status', 'select', options=['enrolled', 'disabled', 'inactive', 'left', 'graduated']),
            ]},
            'guardian': {'label': 'Guardians', 'fields': [
                f('name', 'Full name', required=True),
                f('relation', 'Relation'),
                f('phone', 'Phone', 'phone'),
                f('email', 'Email', 'email'),
                f('student_admission_no', 'Student admission no.', required=True),
            ]},
            'staff': {'label': 'Staff', 'fields': [
                f('name', 'Full name', required=True),
                f('designation', 'Designation'),
                f('email', 'Email', 'email'),
                f('phone', 'Phone', 'phone'),
                f('joined_on', 'Joined on', 'date'),
            ]},
            'attendance': {'label': 'Attendance', 'fields': [
                f('date', 'Date', 'date', required=True),
                f('class', 'Class', required=True),
                f('student_admission_no', 'Admission no.', required=True),
                f('status', 'Status', 'select', required=True, options=['present', 'absent', 'late', 'leave']),
            ]},
            'result': {'label': 'Results & grades', 'fields': [
                f('student_admission_no', 'Admission no.', required=True),
                f('exam', 'Exam', required=True),
                f('subject', 'Subject', required=True),
                f('marks', 'Marks', 'number'),
                f('max_marks', 'Out of', 'number'),
                f('grade', 'Grade'),
                f('publication_status', 'Result visibility', 'select', options=['draft', 'published']),
            ]},
            'fee': {'label': 'Fees', 'fields': [
                f('student_admission_no', 'Admission no.', required=True),
                f('class', 'Class'),
                f('fee_group', 'Fee group'),
                f('fee_head', 'Fee type / head'),
                f('period', 'Period', required=True),
                f('amount', 'Amount', 'number', required=True),
                f('paid_amount', 'Amount paid', 'number'),
                f('status', 'Status', 'select', options=['unpaid', 'partial', 'paid']),
                f('paid_on', 'Paid on', 'date'),
                f('due_on', 'Due date', 'date'),
                f('challan_no', 'Challan no.'),
            ]},
            'fee_structure': {'label': 'Fee groups & types', 'fields': [
                f('fee_group', 'Fee group', required=True),
                f('fee_head', 'Fee type / head', required=True),
                f('class', 'Class', required=True),
                f('amount', 'Amount per period', 'number', required=True),
                f('frequency', 'Frequency', 'select', options=['monthly', 'term', 'annual']),
                f('due_day', 'Due day of month', 'number'),
            ]},
            'fee_discount': {'label': 'Fee discounts', 'fields': [
                f('student_admission_no', 'Student admission no.', required=True),
                f('discount_type', 'Discount type', 'select', required=True, options=['sibling', 'staff_child', 'merit']),
                f('amount', 'Fixed discount amount', 'number'),
                f('percentage', 'Discount percentage', 'number'),
                f('notes', 'Approval notes'),
            ]},
            'fee_carry_forward': {'label': 'Carry-forward balances', 'fields': [
                f('student_admission_no', 'Student admission no.', required=True),
                f('from_period', 'Previous period', required=True),
                f('amount', 'Balance to carry forward', 'number', required=True),
                f('notes', 'Notes'),
            ]},
            'communication': {'label': 'Communications', 'fields': [
                f('date', 'Date', 'date', required=True),
                f('audience', 'Audience'),
                f('subject', 'Subject', required=True),
                f('message', 'Message', 'longtext', required=True),
            ]},
            'class': {'label': 'Classes', 'fields': [
                f('name', 'Class name', required=True),
                f('section', 'Section'),
                f('academic_year', 'Academic year'),
                f('class_teacher', 'Class teacher'),
                f('room', 'Room'),
            ]},
            'school_branding': {'label': 'School branding', 'fields': [
                f('school_name', 'School name', required=True),
                f('tagline', 'School tagline'),
                f('logo_url', 'Logo image URL'),
                f('address', 'School address'),
                f('phone', 'School phone'),
            ]},
            'academic_session': {'label': 'Academic sessions', 'fields': [
                f('name', 'Session name', required=True),
                f('starts_on', 'Starts on', 'date'),
                f('ends_on', 'Ends on', 'date'),
                f('status', 'Status', 'select', options=['upcoming', 'active', 'closed']),
            ]},
            'subject': {'label': 'Subjects', 'fields': [
                f('name', 'Subject name', required=True),
                f('code', 'Subject code'),
                f('class', 'Class'),
                f('teacher', 'Teacher'),
            ]},
            'account': {'label': 'Accounts', 'fields': [
                f('date', 'Entry date', 'date', required=True),
                f('entry_type', 'Entry type', 'select', required=True, options=['income', 'expense']),
                f('category', 'Category', required=True),
                f('amount', 'Amount', 'number', required=True),
                f('description', 'Description', 'longtext'),
                f('reference', 'Reference'),
            ]},
            'salary': {'label': 'Salary', 'fields': [
                f('employee', 'Employee', required=True),
                f('period', 'Pay period', required=True),
                f('base_salary', 'Base salary', 'number', required=True),
                f('allowances', 'Allowances', 'number'),
                f('deductions', 'Deductions', 'number'),
                f('status', 'Status', 'select', options=['pending', 'paid']),
                f('paid_on', 'Paid on', 'date'),
            ]},
            'timetable': {'label': 'Timetable', 'fields': [
                f('class', 'Class', required=True),
                f('subject', 'Subject', required=True),
                f('teacher', 'Teacher'),
                f('weekday', 'Weekday', 'select', required=True, options=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']),
                f('starts_at', 'Starts at'),
                f('ends_at', 'Ends at'),
                f('room', 'Room'),
            ]},
            'homework': {'label': 'Homework', 'fields': [
                f('title', 'Assignment title', required=True),
                f('class', 'Class', required=True),
                f('subject', 'Subject', required=True),
                f('assigned_on', 'Assigned on', 'date'),
                f('due_on', 'Due date', 'date'),
                f('instructions', 'Instructions', 'longtext'),
            ]},
            'behavior': {'label': 'Behaviour & skills', 'fields': [
                f('student_admission_no', 'Student admission no.', required=True),
                f('date', 'Date', 'date', required=True),
                f('area', 'Skill or behaviour area', required=True),
                f('rating', 'Rating', 'select', options=['excellent', 'good', 'developing', 'needs_support']),
                f('observation', 'Observation', 'longtext'),
            ]},
            'store_item': {'label': 'Online store & POS', 'fields': [
                f('item_name', 'Item name', required=True),
                f('sku', 'SKU'),
                f('category', 'Category'),
                f('quantity', 'Quantity', 'number'),
                f('unit_price', 'Unit price', 'number'),
                f('notes', 'Notes'),
            ]},
            'message': {'label': 'Messaging', 'fields': [
                f('date', 'Date', 'date', required=True),
                f('channel', 'Channel', 'select', options=['in_app', 'email', 'other']),
                f('audience', 'Audience'),
                f('subject', 'Subject', required=True),
                f('message', 'Message', 'longtext', required=True),
                f('status', 'Status', 'select', options=['draft', 'ready', 'sent']),
            ]},
            'sms_service': {'label': 'SMS services', 'fields': [
                f('provider', 'Provider name', required=True),
                f('sender_id', 'Sender ID'),
                f('status', 'Status', 'select', options=['planned', 'configured', 'disabled']),
                f('notes', 'Setup notes', 'longtext'),
            ]},
            'live_class': {'label': 'Live classes', 'fields': [
                f('title', 'Class title', required=True),
                f('class', 'Class / section', required=True),
                f('teacher', 'Teacher'),
                f('starts_at', 'Start date and time', required=True),
                f('meeting_link', 'Meeting link'),
                f('notes', 'Notes', 'longtext'),
            ]},
            'question_paper': {'label': 'Question papers', 'fields': [
                f('title', 'Paper title', required=True),
                f('class', 'Class', required=True),
                f('subject', 'Subject', required=True),
                f('exam', 'Exam'),
                f('max_marks', 'Total marks', 'number'),
                f('questions', 'Questions / paper notes', 'longtext'),
            ]},
            'exam': {'label': 'Exams', 'fields': [
                f('title', 'Exam name', required=True),
                f('class', 'Class', required=True),
                f('starts_on', 'Starts on', 'date'),
                f('ends_on', 'Ends on', 'date'),
                f('academic_year', 'Academic year'),
                f('notes', 'Notes', 'longtext'),
            ]},
            'class_test': {'label': 'Class tests', 'fields': [
                f('title', 'Test title', required=True),
                f('class', 'Class', required=True),
                f('subject', 'Subject', required=True),
                f('test_date', 'Test date', 'date'),
                f('max_marks', 'Total marks', 'number'),
                f('notes', 'Notes'),
            ]},
            'event': {'label': 'Events', 'fields': [
                f('title', 'Event title', required=True),
                f('starts_on', 'Starts on', 'date', required=True),
                f('ends_on', 'Ends on', 'date'),
                f('audience', 'Audience'),
                f('details', 'Details', 'longtext'),
            ]},
            'report': {'label': 'Reports', 'fields': [
                f('title', 'Report title', required=True),
                f('report_type', 'Report type'),
                f('class', 'Class'),
                f('period', 'Period'),
                f('summary', 'Summary', 'longtext'),
            ]},
            'certificate': {'label': 'Certificates', 'fields': [
                f('student_admission_no', 'Student admission no.', required=True),
                f('certificate_type', 'Certificate type', required=True),
                f('certificate_no', 'Certificate no.'),
                f('issued_on', 'Issue date', 'date'),
                f('notes', 'Notes'),
            ]},
        },
    },
    'legal': {
        'name': 'Legal Management System',
        'records': {
            'client': {'label': 'Clients', 'fields': [
                f('name', 'Client name', required=True),
                f('type', 'Type', 'select', options=['individual', 'company']),
                f('email', 'Email', 'email'),
                f('phone', 'Phone', 'phone'),
            ]},
            'matter': {'label': 'Matters', 'fields': [
                f('title', 'Matter title', required=True),
                f('client', 'Client', required=True),
                f('court', 'Court / forum'),
                f('status', 'Status', 'select', options=['open', 'pending', 'closed']),
                f('opened_on', 'Opened on', 'date'),
            ]},
            'deadline': {'label': 'Deadlines', 'fields': [
                f('matter', 'Matter', required=True),
                f('due_on', 'Due on', 'date', required=True),
                f('description', 'Description', required=True),
            ]},
            'communication': {'label': 'Communications', 'fields': [
                f('matter', 'Matter', required=True),
                f('date', 'Date', 'date'),
                f('summary', 'Summary', 'longtext', required=True),
            ]},
            'billing_entry': {'label': 'Billing entries', 'fields': [
                f('matter', 'Matter', required=True),
                f('date', 'Date', 'date', required=True),
                f('hours', 'Hours', 'number'),
                f('amount', 'Amount', 'number', required=True),
                f('description', 'Description'),
            ]},
        },
    },
    'finance': {
        'name': 'Finance Management System',
        'records': {
            'counterparty': {'label': 'Counterparties', 'fields': [
                f('name', 'Name', required=True),
                f('type', 'Type', 'select', options=['customer', 'supplier', 'other']),
                f('ntn', 'NTN'),
                f('email', 'Email', 'email'),
            ]},
            'invoice': {'label': 'Invoices', 'fields': [
                f('number', 'Invoice no.', required=True),
                f('counterparty', 'Counterparty', required=True),
                f('date', 'Date', 'date', required=True),
                f('amount', 'Amount', 'number', required=True),
                f('status', 'Status', 'select', options=['draft', 'sent', 'paid', 'void']),
            ]},
            'transaction': {'label': 'Transactions', 'fields': [
                f('date', 'Date', 'date', required=True),
                f('account', 'Account', required=True),
                f('description', 'Description'),
                f('debit', 'Debit', 'number'),
                f('credit', 'Credit', 'number'),
            ]},
            'account': {'label': 'Chart of accounts', 'fields': [
                f('code', 'Code', required=True),
                f('name', 'Name', required=True),
                f('category', 'Category', 'select', options=['asset', 'liability', 'equity', 'income', 'expense']),
            ]},
            'report': {'label': 'Reports', 'fields': [
                f('title', 'Title', required=True),
                f('period', 'Period'),
                f('notes', 'Notes', 'longtext'),
            ]},
        },
    },
}


def record_classes(product_code):
    """Every product also stores uploaded files under the 'file' record class."""
    return [*PRODUCTS.get(product_code, {}).get('records', {}), 'file']


# Records the retention job must never delete, regardless of schedule (FR-23).
PROTECTED_CLASSES = ['billing', 'tax', 'acceptance', 'audit', 'security']
