# Novu Labs Platform — Implementation Plan

Plan for building the platform described in the *Novu Labs SaaS Requirements Baseline* (FR-01…FR-30, NFR-01…NFR-10, PR-01…PR-09). Requirement IDs below refer to that document.

## 1. Starting point

The repo today is `E-School/`: a Vite + React 19 marketing site for the Digital School product (branded "Skoolify"). It has no router, backend, database, or authentication. Its login, signup, and contact forms are demos that do not submit anywhere. Pricing, Terms, and Privacy are static placeholder pages.

Almost everything in the baseline needs a server, so this plan adds a backend and grows the frontend into a marketing site plus an authenticated customer portal plus a staff console.

## 2. Architecture

### 2.1 Stack

| Concern | Choice | Why |
|---|---|---|
| Language | TypeScript everywhere | One language across client and server, with shared validation schemas |
| API | Node 22 + Fastify | Lightweight and fast, with good schema validation support |
| Database | PostgreSQL 16 | Relational data, row-level security for tenancy, reliable transactions for billing |
| ORM / migrations | Prisma (raw SQL for RLS policies and the audit trigger) | Typed queries and reviewable migrations |
| Validation | Zod, shared package | The same rules run in forms and in the API |
| Background jobs | pg-boss (jobs stored in Postgres) | Renewals, exports, SLA timers, and deletions without running Redis |
| File storage | S3-compatible (AWS S3 or Cloudflare R2) with signed URLs | Customer files and export bundles |
| Email | Transactional provider (Postmark or SES) | Acknowledgements, notices, and reminders |
| Payments | Safepay hosted checkout + webhooks; manual bank transfer | FR-17 and FR-18: card data never touches our systems |
| Frontend | Existing Vite/React app + React Router + TanStack Query | Keeps the current site and adds `/app/*` (customer) and `/console/*` (staff) |

### 2.2 Repository layout

Convert to an npm-workspaces monorepo:

```
apps/
  web/        ← current E-School/ (marketing + customer portal + staff console)
  api/        ← Fastify server
  worker/     ← pg-boss job runner (same codebase as api, separate process)
packages/
  shared/     ← Zod schemas, permission constants, state-machine definitions, date/working-day utils
  db/         ← Prisma schema, migrations, RLS SQL, seed data
docs/
```

### 2.3 Tenancy and access control (FR-05, NFR-01, NFR-02, NFR-04)

- Every customer-owned table has `organization_id`. Postgres **row-level security** enforces isolation. The API sets `app.org_id` and `app.actor_id` per transaction, so a missing `WHERE` clause cannot leak data between tenants.
- **Customer RBAC**: permissions are string constants (`students.read`, `billing.manage`, `subscription.cancel`, …). Roles are named permission sets per organization. The seeded roles are Owner, Org Admin, and Member, plus product-specific roles (Teacher, Parent, and so on for Digital School).
- **Staff RBAC** is a separate role set: Support, Billing/Finance, Security, and Platform Admin. By default, staff roles grant access to account, billing, and case data, **not** customer content.
- **Customer-content access by staff** requires a time-boxed access grant tied to a ticket, with a reason. Grants expire automatically and every read is audited (NFR-02).
- **Auth**: email + password (argon2id), httpOnly session cookies, email verification, and password reset. TOTP MFA is mandatory for staff and optional for customers, with an org-level setting to require it. Login rate limiting and lockout.

### 2.4 Audit log (FR-25, NFR-09)

- Append-only `audit_event` table with actor, actor type (user/staff/system), organization, event type, target type and ID, timestamp, IP, user agent, and a JSON diff/context field. The application's DB role has no `UPDATE` or `DELETE` rights on it.
- Optional hash chain (each row stores a hash of the previous row) so tampering can be detected.
- Written from the service layer for every state change in billing, cancellation, refund, privacy, policy, role, access-grant, and abuse flows, plus login and security events.

## 3. Data model

These are the core tables; the section 6 entities map directly onto them. Customer content tables are per product (section 7).

```
organization(id, legal_name, org_type, status[active|restricted|closed], created_at)
org_contact(id, organization_id, kind[owner|billing|technical|privacy], name, email, phone)
user(id, email, password_hash, mfa_secret?, status, created_at)
membership(user_id, organization_id, role_id, status)
role(id, organization_id?, scope[org|staff], name) ; role_permission(role_id, permission)
staff_access_grant(id, staff_user_id, organization_id, ticket_id, reason, expires_at, revoked_at)

product(id, code[digital_school|legal|finance], name)
plan(id, product_id, code, name, status)
plan_price(id, plan_id, version, currency, amount, interval[month|year|custom], setup_fee, usage_terms, tax_rule_id, effective_from)
plan_limit(plan_price_id, key, value)            -- users, students, storage…
feature_flag(plan_price_id, key)

policy_document(id, type[terms|privacy|refund|dpa|ai_notice], version, effective_date, status[draft|published|retired], body_md, material_change bool)
policy_notice(id, policy_document_id, organization_id, sent_at, channel)  -- FR-29 communication record

order(id, organization_id, product_id, plan_price_id, seats, term_start, term_end,
      auto_renew bool, renewal_period, renewal_amount_basis, support_commitment,
      contract_ref?, supersedes_public_terms bool, governing_law default 'PK', liability_cap? , status)
order_line(id, order_id, kind[subscription|setup|implementation|customization|training|white_label|upgrade], description, amount, delivery_status)
acceptance(id, order_id, organization_id, user_id, policy_document_id, accepted_at, ip, user_agent, disclosure_snapshot jsonb)

subscription(id, organization_id, order_id, status, current_period_start, current_period_end, auto_renew, cancel_at?, restricted_reason?)
invoice(id, organization_id, subscription_id?, number, currency, subtotal, tax, total, status[draft|open|paid|void|refunded|partially_refunded], issued_at, due_at)
payment(id, invoice_id, method[safepay|bank_transfer|other_approved], status, amount, gateway_ref, tracker_ref, paid_at, payer_name?)
payment_event(id, payment_id, gateway, raw_payload_redacted, received_at)   -- webhook log

cancellation(id, organization_id, subscription_id, requested_by_user_id?, channel[portal|support], account_email, invoice_ref, reason? , submitted_at, acknowledged_at, effective_date, renewal_stopped bool, status)
refund_case(id, organization_id, payment_id, kind[initial|renewal_dispute|special_service|other], reason_code, description, within_voluntary_window bool,
            status, requested_at, complete_at?, response_due, decision[approved|partially_approved|declined]?, decision_rationale, decided_by, decided_at,
            amount_approved, refund_method[original|verified_alternative], initiation_due, initiated_at, provider_ref, settled_at)
refund_case_message(id, refund_case_id, author_type, body, attachment_ids, created_at)

privacy_request(id, requester_email, requester_name, type[access|correction|deletion], description, verification_status, verified_at,
                controller[novu_labs|customer|mixed], routed_organization_id?, status, response_summary, closed_at)

export_job(id, organization_id, product_id, requested_by, status, file_key, expires_at)
retention_schedule(id, product_id, order_id?, record_class, retain_for?, action[delete|anonymize], after_event[termination|record_closed], confirmed bool)
legal_hold(id, organization_id, scope, reason, placed_by, released_at?)
deletion_run(id, organization_id, schedule_id, started_at, finished_at, counts jsonb)

ticket(id, organization_id?, kind[support|incident|service_fault|security|abuse_report], severity, subject, status, assignee, created_at)
integration(id, code, name, category[payment|bank|messaging|government|ai|analytics], terms_url, availability_note)
org_integration(organization_id, integration_id, enabled, enabled_by, disclosure_acceptance_id?)
feedback(id, organization_id?, user_id?, body, created_at)   -- no attachments, no links to content records
audit_event(...)   -- see 2.4
```

Money is stored as integer minor units plus a currency code.

## 4. Key workflows as state machines

The transition tables live in `packages/shared` so the UI and the API agree. Every transition writes an audit event.

**Subscription**: `pending_acceptance → pending_payment → active → (cancel_scheduled) → expired`. Side states are `past_due` and `restricted` (abuse, FR-26).
- Activation (FR-03) happens only on a verified payment webhook or when finance staff mark a bank transfer or approved arrangement as received. It then emails the activation instructions.

**Renewal engine** (FR-07, FR-09, PR-03, PR-04). A daily job:
- Renews only if `auto_renew = true` **and** an `acceptance` row exists whose disclosure snapshot contains the renewal period and amount basis. Without that snapshot, the subscription does not renew and billing staff are alerted.
- Skips renewal when a cancellation exists with `submitted_at < current_period_end`.
- If a renewal charge still happens after a timely cancellation (for example because the payment provider raced the cancellation), the job automatically opens a `refund_case(kind=renewal_dispute)`.

**Cancellation** (FR-08, FR-09):
- An Owner, or a user with `subscription.cancel`, can cancel from the portal. Guests can use a public support form that requires organization, product, account email, and invoice or transaction reference.
- The reason field is optional.
- Flow: submitted → acknowledgement email sent immediately → staff confirm (or auto-confirm for portal requests) → effective date defaults to `current_period_end` → `renewal_stopped = true` → access continues until the effective date → export reminder emails sent at confirmation, 7 days before, and 1 day before the effective date.

**Refund case** (FR-10…FR-16, PR-01, PR-02): `submitted → (info_requested ↔ customer_replied) → under_review → decided → initiated → settled | failed`.
- `within_voluntary_window` is computed as `requested_at − first_payment.paid_at ≤ 7 calendar days`. Requests outside the window are **flagged, not blocked**, and reviewers see a banner: *"Outside voluntary window — check statutory remedies before declining"* (PR-01).
- Reason codes: `failed_activation`, `duplicate_charge`, `incorrect_amount`, `unauthorized_txn`, `material_service_fault`, `renewal_after_cancellation`, `billing_error`, `service_failure`, `statutory_right`, `special_service_partial`, `other`.
- "Not used" is not a reason code, and the decision form has no "customer used the service" decline option (PR-02).
- SLA timers use working days from a configurable holiday calendar (Pakistan by default). `response_due` is 7 working days after the case becomes complete. `initiation_due` is 14 working days after approval. Staff queues show cases near or past these dates.
- Partial refunds (FR-16): the calculator takes the order lines, marks each one delivered or undelivered, proposes an amount, lets staff override it with a rationale, and emails the breakdown.

**Privacy request** (FR-21): public form → email OTP identity verification → staff set the controller:
- **Novu Labs** controls the data (account, billing, or marketing data): handled directly.
- **Customer** controls the data (student, legal matter, or finance records): the request is routed to that organization's privacy contact with a notification, and the requester is told who controls their data.
- **Mixed**: split into both paths.

Each request closes with a recorded response summary. A deletion request checks legal holds and billing/tax retention first and records any partial refusal with its legal basis.

**Security incident** (section 5 of the baseline): ticket with `kind=security` → triage severity → optional protective actions (revoke sessions, force password reset, restrict organization, disable an integration) from the ticket, each audited → investigation view that filters `audit_event` by organization, actor, and time window → notification log. Response targets are left configurable because they are an open item.

## 5. Payments (FR-17, FR-18)

- **Safepay**: create the checkout server-side, redirect to Safepay's hosted page, and confirm payment **only** from a signature-verified webhook, never from the browser return URL. Webhook handling is idempotent on the gateway reference, and raw payloads are stored with card details removed.
- **Recurring charges**: whether Safepay supports tokenized automatic recurring charges for our merchant account must be confirmed. If it doesn't, the renewal engine issues a renewal invoice with a payment link before the period ends and follows past-due handling if it goes unpaid. The plan works either way.
- **Bank transfer**: the invoice shows bank details. The customer uploads proof, and finance staff reconcile it by setting the payment to paid and recording the bank reference, which triggers activation or renewal.
- **Card-data guard**: support, cancellation, refund, and ticket text fields run a Luhn-plus-length check on the server. Likely card numbers or CVVs are rejected with an inline message telling the customer not to send card details. Nothing that looks like a card number is stored.

## 6. Data export, retention, and deletion (FR-22, FR-23, PR-09)

- **Export**: each product module implements `exportOrganization(orgId) → stream` (CSV/JSON per entity plus original files, in a ZIP). It runs as a job, is stored with a 7-day signed URL, is audited, and is available to Owners and Admins until access ends. The "export before access ends" check is covered by the cancellation reminders.
- **Retention**: `retention_schedule` rows define per product/order behavior. The deletion job **does nothing for a record class without a `confirmed` schedule** (PR-09), and it skips anything under a `legal_hold`. Billing, tax, acceptance, and audit records have their own record classes so they can outlive content deletion.
- **Backups**: backup rotation is documented as a separate policy value, shown in deletion confirmations as "residual copies in backups are overwritten on the backup rotation cycle" with the configured period once it is confirmed.

## 7. Product modules (FR-19, FR-20, NFR-08)

Each product is a module with its own tables, permissions, exporter, and retention record classes. All modules share the core (organizations, billing, audit). They get typed tables rather than a generic entity-attribute-value store, plus a `custom_fields jsonb` column per main entity for configurability.

- **Digital School**, built first because it is this repo's product: student, guardian, staff, class/section, enrollment, attendance, assessment/result/grade, fee plan/fee invoice (these are the school's fees to parents, separate from our SaaS invoices), communication/announcement, and files.
- **Legal Management System**: client, matter, document, deadline, communication, and time/billing entry.
- **Finance Management System**: counterparty, invoice, transaction, ledger/account, and report definition.

Plan limits (seats, students, storage) are enforced in the API from `plan_limit`.

### 7.1 Digital School dashboard requirements (updated)

The school portal uses one role selector at login (Admin, Employee / Teacher, Student, Guardian) and tenant-scoped dashboard endpoints under `/api/v1/dashboard/<role>/`. The sidebar and school-record APIs enforce module permissions. A guardian can switch only among student records explicitly linked to their account.

Admin dashboard widgets include active student/staff/class counts, attendance by class, fee collections and defaulters, exams, income/expenses, notices/events, quick actions, and the Novu subscription summary. Employee dashboards show assigned timetable/classes, attendance action, pending marks and homework. Student and guardian dashboards show attendance, fee statements, results, homework, notices and upcoming exams.

Digital School records include fee groups/types and class amounts, discounts, carry-forward balances, monthly challans, attendance, class/session promotion, disabled students, and CSV student import with row errors. Browser-printable admission letters, fee slips and result cards use school branding. Automated challan generation is included in the idempotent `run_jobs` command, which should be scheduled by deployment.

Dashboard aggregates use a 20-second cache. Set `REDIS_URL` in deployment to use Django's Redis cache backend; local development uses in-process memory caching.

The following remain phase 2 or require a payment integration decision: online school-fee checkout, payroll slips, income/expense and transport dashboards, online exams/quizzes, and job letters. SaaS subscription billing and cancellation are separate from parent-facing school-fee payments.

## 8. Remaining functional areas

| Req | Implementation |
|---|---|
| FR-06 | Portal billing page: plan, price, interval, setup/usage charges, tax, next renewal date and amount, invoice list with PDFs, payment status and references |
| FR-24 | Ticketing in the portal and console, email notifications, status tracking |
| FR-26 | Console action "Restrict organization" with a required reason, sets status `restricted` (read-only, or blocked login depending on severity), sends a notice email unless suppressed with a justification, fully audited |
| FR-27 | Public `/integrations` page generated from the `integration` table, showing terms links and availability, plus per-org enable toggles |
| FR-28 | AI and analytics features are off by default per org. Enabling one requires an admin to accept a feature-specific `policy_document(type=ai_notice)`. AI output renders in a component with a fixed "AI-generated — review before use; not professional advice" label |
| FR-29 | Policy admin in the console: draft → publish with an effective date. Marking a change "material" queues notices to Owners of active orgs and prompts re-acceptance at their next login |
| FR-30 | In-app feedback form writing to `feedback`, with no attachment or record-link fields |
| NFR-06 | `order.sla_schedule_ref` is null unless a signed SLA exists. The UI shows uptime or credit terms only when it is set |
| NFR-10 | `order.supersedes_public_terms` and `contract_ref` let signed agreements take precedence. Customer notices include a fixed line preserving statutory rights |

## 9. Delivery phases

Each phase ends deployable. Phases 3 and 1–2 can run in parallel if there are two developers.

| Phase | Scope | Requirements | Needs confirmed first (baseline §8) |
|---|---|---|---|
| **0. Foundations** | Monorepo, CI (lint, typecheck, tests), Postgres + migrations, Fastify skeleton, auth + MFA, organizations, memberships, RBAC, RLS, audit log, React Router with `/app` and `/console` shells, staging environment | FR-04, FR-05, FR-25, NFR-01, NFR-02, NFR-04 | Hosting location |
| **1. Sell & activate** | Plan catalog, policy versions, order builder (self-serve and staff-built), checkout with renewal disclosure, acceptance capture, Safepay + bank transfer, invoices, activation, billing page | FR-01–03, FR-06, FR-07, FR-17, FR-18, FR-29, PR-04, PR-05, PR-08 | Legal name/address, plan catalogue, currencies, taxes, Safepay merchant details and recurring capability |
| **2. Cancel & refund** | Renewal engine, cancellation (portal + public form), refund cases, working-day SLA calendar, renewal disputes, partial-refund calculator, staff queues, email templates | FR-08–FR-16, PR-01–PR-03 | Refund approval authority, evidence standards, cancellation control availability |
| **3. Digital School core** | School records module, plan limits, product RBAC roles, file storage | FR-19, FR-20 (school), NFR-08 | — |
| **4. Data rights** | Exports, retention schedules, legal holds, deletion job, privacy request workflow and routing | FR-21–FR-23, PR-09 | Retention/deletion/backup schedules, privacy email, subprocessors |
| **5. Operations** | Tickets and incidents, abuse restriction, integrations registry, AI/analytics disclosure framework, feedback, SLA fields | FR-24, FR-26–FR-28, FR-30, NFR-05, NFR-06 | Support channels, incident targets, AI provider decisions |
| **6. More products** | Legal Management and Finance Management modules on the same core | FR-20 (legal, finance), NFR-07 | Product-specific processing schedules |

## 10. Testing and acceptance

- **Unit tests** for state machines, the refund window, the working-day calculator, the card-number detector, and the renewal eligibility rules. These encode PR-01…PR-04 and are the highest-value tests.
- **Integration tests** against a real Postgres, including RLS tests showing that org A's session cannot read org B's rows and that staff without a grant cannot read customer content.
- **Webhook tests** using recorded Safepay payloads: signature failure, duplicate delivery, out-of-order events.
- **End-to-end tests** (Playwright), one per baseline §9 acceptance criterion:
  1. View order, plan, fees, renewal terms, and accepted policy versions
  2. Cancel → acknowledgement + effective date
  3. Timely cancellation → renewal job does not charge, and the change is audited
  4. Refund request → staff review → decision → initiation → settlement tracked
  5. Role permissions deny unauthorized records and functions, for users and staff
  6. Privacy request verified, routed by controller, closed with a response
  7. Export available before access ends
  8. Deletion follows a confirmed schedule only and never claims an unconfirmed purge period
  9. Audit trail present for policy, security, billing, cancellation, and refund actions

## 11. Issues in the current site to resolve alongside

- **Branding**: the baseline names Novu Labs as the operator, while the site is branded "Skoolify". The Terms, Privacy, and Refund pages need the operator's legal name (open item 1) and the product name to be consistent.
- **Unverified marketing claims**: the homepage says "#1 globally ranked · verified", "125,000+ schools", and shows testimonials attributed to named people at real schools. Consumer-protection rules generally require claims like these to be substantiated. Confirm them or remove them before launch.
- **Pricing**: the FAQ says "Skoolify Basic is free", while the baseline assumes paid subscriptions. The pricing page must match the plan catalogue from Phase 1.
- **Self-hosted Pro**: the site offers a self-hosted product. Self-hosted deployments fall outside this SaaS billing and data-handling design and need their own licence terms.
