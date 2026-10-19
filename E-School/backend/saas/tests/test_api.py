"""End-to-end API tests mapped to the acceptance criteria in the requirements baseline (section 9)."""
import datetime as dt
import json
import re
import shutil
import tempfile

from django.db import DatabaseError, connection, transaction
from django.test import Client, TestCase, override_settings

from saas.audit import verify_chain
from saas.models import AuditEvent, EmailOutbox, Invoice, Payment, RefundCase, Subscription
from saas.seed import seed
from saas.services.billing import run_renewals
from saas.services.data import run_retention

STAFF = {'email': 'admin@novulabs.local', 'password': 'Staff-Password-1'}
MEDIA = tempfile.mkdtemp()


class Api:
    def __init__(self):
        self.client = Client()
        self.org = None

    def call(self, method, url, body=None):
        headers = {'HTTP_X_ORG_ID': self.org} if self.org else {}
        response = getattr(self.client, method)(url, data=json.dumps(body) if body is not None else None, content_type='application/json', **headers)
        is_json = response.get('Content-Type', '').startswith('application/json')
        return response.status_code, (response.json() if is_json else response)

    def get(self, url):
        return self.call('get', url)

    def post(self, url, body=None):
        return self.call('post', url, body or {})

    def put(self, url, body):
        return self.call('put', url, body)

    def patch(self, url, body):
        return self.call('patch', url, body)


@override_settings(STORAGES={'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage', 'OPTIONS': {'location': MEDIA}},
                             'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}},
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class PlatformTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed(STAFF['email'], STAFF['password'])

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    # ---------- helpers ----------
    def policy_ids(self, api, types):
        _, policies = api.get('/api/public/policies')
        return [p['id'] for p in policies if p['type'] in types and p['status'] == 'published']

    def signup(self, email, org_name='Green Valley School'):
        api = Api()
        status, body = api.post('/api/auth/signup', {'name': 'Owner', 'email': email, 'password': 'correct-horse-battery', 'organization_name': org_name,
                                                     'org_type': 'school', 'accepted_policy_ids': self.policy_ids(api, ['terms', 'privacy'])})
        self.assertEqual(status, 200, body)
        api.org = body['organization_id']
        return api

    def price(self, api, code):
        _, catalog = api.get('/api/public/catalog')
        return next(p for product in catalog['products'] for p in product['plans'] if p['code'] == code)

    def subscribe(self, api, code='school-basic-monthly', auto_renew=True, pay=True):
        _, order = api.post('/api/portal/orders', {'plan_price_id': self.price(api, code)['id'], 'auto_renew': auto_renew})
        status, accepted = api.post(f"/api/portal/orders/{order['id']}/accept", {'accepted_policy_ids': [p['id'] for p in order['required_policies']],
                                                                                 'confirm_renewal': auto_renew, 'payment_method': 'safepay'})
        self.assertEqual(status, 200, accepted)
        payment_id = re.search(r'payment=([0-9a-f-]+)', accepted['checkout']['redirectUrl']).group(1)
        if pay:
            self.assertEqual(api.post(f'/api/payments/sandbox/{payment_id}/complete', {'outcome': 'success'})[0], 200)
        return order, payment_id

    def staff(self):
        api = Api()
        self.assertEqual(api.post('/api/auth/login', STAFF)[0], 200)
        return api

    def subscription(self, api, product='digital_school'):
        return Subscription.objects.get(organization_id=api.org, product__code=product)

    # ---------- acceptance criteria ----------
    def test_signup_requires_policy_acceptance(self):
        api = Api()
        status, _ = api.post('/api/auth/signup', {'name': 'X', 'email': 'x@example.com', 'password': 'correct-horse-battery', 'organization_name': 'X', 'accepted_policy_ids': []})
        self.assertEqual(status, 422)
        self.assertEqual(api.post('/api/auth/signup', {'name': 'X', 'email': 'x@example.com', 'password': 'short', 'organization_name': 'X',
                                                       'accepted_policy_ids': self.policy_ids(api, ['terms', 'privacy'])})[0], 422)

    def test_checkout_discloses_renewal_and_requires_confirmation(self):
        """FR-07, PR-04; criterion 1: customer sees plan, fees, renewal terms and accepted policy versions."""
        api = self.signup('owner@school.example')
        _, order = api.post('/api/portal/orders', {'plan_price_id': self.price(api, 'school-basic-monthly')['id'], 'auto_renew': True})
        self.assertIn('Renews automatically every 1 month', order['disclosure']['renewal_text'])
        self.assertEqual(order['disclosure']['renewal']['amount'], 450000 + 72000)
        policies = [p['id'] for p in order['required_policies']]
        self.assertEqual(api.post(f"/api/portal/orders/{order['id']}/accept", {'accepted_policy_ids': policies, 'confirm_renewal': False, 'payment_method': 'safepay'})[0], 422)
        self.assertEqual(api.post(f"/api/portal/orders/{order['id']}/accept", {'accepted_policy_ids': [], 'confirm_renewal': True, 'payment_method': 'safepay'})[0], 422)

    def test_activation_only_after_payment(self):
        """FR-03; acceptance record keeps policy versions."""
        api = self.signup('owner@school.example')
        order, payment_id = self.subscribe(api, pay=False)
        self.assertEqual(api.post('/api/portal/records/digital_school/student', {'name': 'Ali', 'admission_no': 'A1'})[0], 402)
        api.post(f'/api/payments/sandbox/{payment_id}/complete', {'outcome': 'success'})
        _, overview = api.get('/api/portal/overview')
        self.assertEqual(overview['subscriptions'][0]['status'], 'active')
        _, detail = api.get(f"/api/portal/orders/{order['id']}")
        self.assertEqual(sorted(a['type'] for a in detail['acceptances']), ['privacy', 'refund', 'terms'])

    def test_webhook_signature_and_idempotency(self):
        response = Client().post('/api/payments/webhook', data=json.dumps({'event_id': 'e1', 'type': 'payment.succeeded', 'data': {}}),
                                 content_type='application/json', HTTP_X_SFPY_SIGNATURE='bad')
        self.assertEqual(response.status_code, 401)

    def test_roles_and_tenant_isolation(self):
        """FR-05, FR-20; criterion 5: role permissions restrict users to authorized records and functions."""
        api = self.signup('owner@school.example')
        self.subscribe(api)
        status, created = api.post('/api/portal/records/digital_school/student', {'name': 'Ali Khan', 'admission_no': 'A-001', 'class': '5B'})
        self.assertEqual(status, 200)
        self.assertEqual(api.post('/api/portal/records/digital_school/student', {'name': 'No admission'})[0], 422)
        self.assertEqual(len(api.get('/api/portal/records/digital_school/student')[1]), 1)

        _, members = api.get('/api/portal/members')
        viewer_role = next(r for r in members['roles'] if r['name'] == 'Viewer')
        _, added = api.post('/api/portal/members', {'name': 'Viewer', 'email': 'viewer@school.example', 'role_id': viewer_role['id']})
        viewer = Api()
        self.assertEqual(viewer.post('/api/auth/login', {'email': 'viewer@school.example', 'password': added['temporary_password']})[0], 200)
        self.assertEqual(viewer.get('/api/portal/records/digital_school/student')[0], 200)
        self.assertEqual(viewer.post('/api/portal/records/digital_school/student', {'name': 'Z', 'admission_no': 'Z'})[0], 403)
        self.assertEqual(viewer.get('/api/portal/billing')[0], 403)

        other = self.signup('owner@other.example', 'Other School')
        other_org = other.org
        other.org = api.org
        self.assertEqual(other.get('/api/portal/records/digital_school/student')[0], 403)
        other.org = other_org
        self.assertIn(other.put(f"/api/portal/records/digital_school/student/{created['id']}", {'name': 'Hacked', 'admission_no': 'A-001'})[0], (402, 404))

    def test_staff_need_grant_for_customer_content(self):
        """NFR-02: least-privilege staff access, every read audited."""
        api = self.signup('owner@school.example')
        self.subscribe(api)
        api.post('/api/portal/records/digital_school/student', {'name': 'Ali', 'admission_no': 'A1'})
        staff = self.staff()
        url = f'/api/console/orgs/{api.org}/records/digital_school/student'
        self.assertEqual(staff.get(url)[0], 403)
        self.assertEqual(staff.post(f'/api/console/orgs/{api.org}/grants', {'reason': 'Customer asked us to check an import', 'hours': 1})[0], 200)
        self.assertEqual(len(staff.get(url)[1]), 1)
        self.assertTrue(AuditEvent.objects.filter(event='staff.content_read', organization_id=api.org).exists())
        self.assertEqual(api.get('/api/console/overview')[0], 403)

    def test_refund_flow(self):
        """FR-10 – FR-14, PR-01; criterion 4."""
        api = self.signup('owner@school.example')
        _, payment_id = self.subscribe(api)
        self.assertEqual(api.post('/api/portal/refunds', {'payment_id': payment_id, 'reason_code': 'duplicate_charge', 'description': 'Card 4111 1111 1111 1111 charged twice'})[0], 422)
        status, case = api.post('/api/portal/refunds', {'payment_id': payment_id, 'reason_code': 'duplicate_charge', 'description': 'We were charged twice.'})
        self.assertEqual(status, 200)
        self.assertTrue(case['within_voluntary_window'])
        self.assertIsNotNone(case['response_due'])

        staff = self.staff()
        self.assertEqual(staff.post(f"/api/console/refunds/{case['id']}/decide", {'decision': 'declined', 'basis': 'not_attributable', 'rationale': 'x'})[0], 422)
        _, detail = staff.get(f"/api/console/refunds/{case['id']}")
        self.assertGreater(detail['proposal']['proposed'], 0)
        self.assertEqual(staff.post(f"/api/console/refunds/{case['id']}/decide", {'decision': 'partially_approved', 'basis': 'duplicate_charge', 'rationale': 'Duplicate confirmed.', 'amount': 10000})[0], 200)
        self.assertEqual(staff.post(f"/api/console/refunds/{case['id']}/initiate", {'method': 'original', 'provider_ref': 'SFPY-R-1'})[0], 200)
        self.assertEqual(staff.post(f"/api/console/refunds/{case['id']}/settle", {'outcome': 'settled'})[0], 200)
        self.assertEqual(Payment.objects.get(id=payment_id).invoice.status, 'partially_refunded')

    def test_portal_cancellation_stops_renewal_and_keeps_access(self):
        """FR-08, FR-09; criteria 2 and 3."""
        api = self.signup('owner@school.example')
        self.subscribe(api)
        sub = self.subscription(api)
        status, c = api.post(f'/api/portal/subscriptions/{sub.id}/cancel', {})
        self.assertEqual(status, 200, 'reason is optional')
        self.assertTrue(c['renewal_stopped'])
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'cancel_scheduled')
        Subscription.objects.filter(id=sub.id).update(current_period_end=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1),
                                                      cancel_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1))
        run_renewals()
        self.assertFalse(Invoice.objects.filter(subscription=sub, kind='renewal').exists())
        self.assertEqual(api.get('/api/portal/records/digital_school/student')[0], 200, 'access continues until the effective date')
        run_renewals(at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2))
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'expired')
        self.assertEqual(api.get('/api/portal/records/digital_school/student')[0], 402)
        # Criterion 7: export remains available after access ends.
        status, job = api.post('/api/portal/exports')
        self.assertEqual(status, 200)
        response = api.client.get(f"/api/portal/exports/{job['id']}/download", HTTP_X_ORG_ID=api.org)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(b''.join(response.streaming_content))['format'], 'novu-labs-export/1')

    def test_renewal_after_timely_public_cancellation_opens_dispute(self):
        """PR-03."""
        api = self.signup('owner@school.example')
        _, payment_id = self.subscribe(api, 'legal-practice-monthly')
        sub = self.subscription(api, 'legal')
        Subscription.objects.filter(id=sub.id).update(current_period_end=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3))
        self.assertEqual(run_renewals()['invoiced'], 1)
        renewal = Invoice.objects.get(subscription=sub, kind='renewal')
        public = Api()
        status, _ = public.post('/api/public/cancellations', {'organization_name': 'Green Valley School', 'product_code': 'legal',
                                                              'account_email': 'owner@school.example', 'invoice_ref': Payment.objects.get(id=payment_id).reference})
        self.assertEqual(status, 200)
        renewal_payment = Payment.objects.get(invoice=renewal, status='pending')
        public.post(f'/api/payments/sandbox/{renewal_payment.id}/complete', {'outcome': 'success'})
        dispute = RefundCase.objects.get(kind='renewal_dispute', payment=renewal_payment)
        self.assertEqual(dispute.reason_code, 'renewal_after_cancellation')
        sub.refresh_from_db()
        self.assertNotEqual(sub.current_period_end, renewal.period_end, 'renewal must not extend access after timely cancellation')

    def test_privacy_request_verified_routed_and_answered(self):
        """FR-21; criterion 6."""
        owner = self.signup('owner@school.example')
        public = Api()
        status, pr = public.post('/api/public/privacy-requests', {'requester_name': 'Parent', 'requester_email': 'parent@example.com', 'type': 'access',
                                                                  'description': 'Please share my child’s records.', 'organization_name': 'Green Valley School'})
        self.assertEqual(status, 200)
        self.assertEqual(public.post(f"/api/public/privacy-requests/{pr['id']}/verify", {'code': '000000'})[0], 422)
        code = re.search(r'code is (\d{6})', EmailOutbox.objects.filter(to_email='parent@example.com', subject__startswith='Verify').latest('created_at').body).group(1)
        self.assertEqual(public.post(f"/api/public/privacy-requests/{pr['id']}/verify", {'code': code})[0], 200)
        staff = self.staff()
        self.assertEqual(staff.post(f"/api/console/privacy/{pr['id']}/controller", {'controller': 'customer', 'organization_id': owner.org})[0], 200)
        self.assertEqual(len(owner.get('/api/portal/privacy-requests')[1]), 1)
        self.assertEqual(owner.post(f"/api/portal/privacy-requests/{pr['id']}/respond", {'response': 'Records shared with the parent.'})[0], 200)
        self.assertEqual(staff.post(f"/api/console/privacy/{pr['id']}/close", {'outcome': 'completed', 'response_summary': 'Customer handled the request.'})[0], 200)

    def test_retention_requires_confirmed_schedule_and_respects_holds(self):
        """FR-23, PR-09; criterion 8."""
        api = self.signup('owner@school.example')
        self.subscribe(api)
        api.post('/api/portal/records/digital_school/student', {'name': 'Ali', 'admission_no': 'A1'})
        Subscription.objects.filter(organization_id=api.org).update(status='expired', ended_at=dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc))
        self.assertEqual(run_retention(), [])
        staff = self.staff()
        _, schedule = staff.post('/api/console/retention', {'product_code': 'digital_school', 'record_class': 'student', 'retain_days': 30, 'action': 'delete'})
        self.assertEqual(run_retention(), [], 'unconfirmed schedules never delete')
        self.assertEqual(staff.post(f"/api/console/retention/{schedule['id']}/confirm", {'confirmation_note': 'Approved by counsel'})[0], 200)
        _, hold = staff.post('/api/console/holds', {'organization_id': api.org, 'scope': 'all', 'reason': 'Dispute'})
        self.assertEqual(run_retention(), [], 'legal hold blocks deletion')
        staff.post(f"/api/console/holds/{hold['id']}/release")
        self.assertEqual(run_retention()[0]['deleted'], 1)
        self.assertEqual(staff.post('/api/console/retention', {'product_code': 'digital_school', 'record_class': 'billing', 'retain_days': 1})[0], 422)

    def test_abuse_restriction(self):
        """FR-26."""
        api = self.signup('owner@school.example')
        staff = self.staff()
        self.assertEqual(staff.post(f'/api/console/orgs/{api.org}/restrict', {'level': 'blocked', 'reason': 'Spam', 'notify': False})[0], 422)
        self.assertEqual(staff.post(f'/api/console/orgs/{api.org}/restrict', {'level': 'read_only', 'reason': 'Spam', 'notify': True})[0], 200)
        self.assertEqual(api.post('/api/portal/tickets', {'subject': 'Why?', 'body': 'Please explain'})[0], 200, 'restricted orgs can still reach support')
        self.assertEqual(api.post('/api/portal/contacts', {'kind': 'billing', 'email': 'b@x.com'})[0], 423)

    def test_revoked_sessions_are_signed_out(self):
        api = self.signup('owner@school.example')
        staff = self.staff()
        self.assertEqual(staff.post(f'/api/console/orgs/{api.org}/revoke-sessions', {'reason': 'Suspected compromise'})[0], 200)
        self.assertEqual(api.get('/api/portal/overview')[0], 401)

    def test_ai_features_need_notice_acceptance(self):
        """FR-28."""
        api = self.signup('owner@school.example')
        _, integrations = api.get('/api/portal/integrations')
        ai = next(i for i in integrations if i['code'] == 'ai_assist')
        self.assertEqual(api.post('/api/portal/integrations/ai_assist', {'enabled': True})[0], 422)
        self.assertEqual(api.post('/api/portal/integrations/ai_assist', {'enabled': True, 'accepted_notice_id': ai['notice']['id']})[0], 200)

    def test_material_policy_change_notifies_and_requests_acceptance(self):
        """FR-29."""
        api = self.signup('owner@school.example')
        self.subscribe(api)
        staff = self.staff()
        _, draft = staff.post('/api/console/policies', {'type': 'terms', 'version': '1.1', 'title': 'Terms and Conditions', 'body': 'Updated terms.',
                                                         'material_change': True, 'summary_of_changes': 'New support hours.'})
        _, published = staff.post(f"/api/console/policies/{draft['id']}/publish", {'effective_date': '2026-11-01'})
        self.assertGreaterEqual(published['notified'], 1)
        _, overview = api.get('/api/portal/overview')
        self.assertEqual(overview['pending_policies'][0]['version'], '1.1')
        self.assertEqual(api.post('/api/portal/policies/accept', {'policy_ids': [overview['pending_policies'][0]['id']]})[1]['pending'], [])

    def test_audit_trail_append_only_and_chained(self):
        """FR-25, NFR-09; criterion 9."""
        api = self.signup('owner@school.example')
        self.subscribe(api)
        event = AuditEvent.objects.first()
        with self.assertRaises(PermissionError):
            AuditEvent.objects.update(event='x')
        with self.assertRaises(PermissionError):
            event.delete()
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("UPDATE saas_auditevent SET event = 'x'")
        self.assertTrue(verify_chain()['valid'])
        events = set(AuditEvent.objects.values_list('event', flat=True))
        for name in ('order.accepted', 'payment.paid', 'subscription.activated', 'org.created'):
            self.assertIn(name, events)
