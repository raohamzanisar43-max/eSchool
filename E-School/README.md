# Skoolify / Novu Labs platform

The marketing site plus the subscription platform described in the Novu Labs SaaS requirements baseline. It covers Digital School, the Legal Management System and the Finance Management System.

- **Frontend**: React (JavaScript) with Vite, in `frontend/`. Public pages, the customer portal (`/app`) and the staff console (`/console`).
- **Backend**: Django, in `backend/`. JSON API under `/api/`. The project is `novu`, and all platform code is in the `saas` app.

## Running locally

Requires Python 3.12+ and Node 20+.

```bash
pip install -r backend/requirements.txt
python backend/manage.py migrate
python backend/manage.py seed   # plans, draft policies, holidays and a staff login (printed once)

cd frontend
npm install
npm run api    # Django on http://localhost:8000
npm run dev    # React on http://localhost:5173 (proxies /api to Django), in a second terminal
npm test       # Django test suite
```

Set `SEED_STAFF_EMAIL` / `SEED_STAFF_PASSWORD` before seeding to choose the staff login.

To try the full flow:

1. Sign up at `/signup`.
2. Choose a plan and review the order and renewal disclosure.
3. Pay on the sandbox checkout page.
4. Add records.
5. Cancel or request a refund from Billing.
6. Handle the case in `/console`.

**Scheduled jobs.** Renewals, expiry and retention run via `python backend/manage.py run_jobs`. Schedule it hourly with cron or Windows Task Scheduler. Staff can also run it from the console.

**Production.** Run `npm run build` in `frontend/`, then serve Django with a WSGI server (for example `gunicorn novu.wsgi`, or `waitress` on Windows). Set these environment variables:

- `DJANGO_DEBUG=0`
- `DJANGO_SECRET_KEY`
- `DJANGO_ALLOWED_HOSTS`
- `DJANGO_CSRF_TRUSTED_ORIGINS`
- Safepay settings (see below)
- `SERVE_FRONTEND=1`, if Django should also serve `frontend/dist/`

Settings live in `backend/novu/settings.py`.

## Configuration

| Variable | Purpose |
|---|---|
| `OPERATOR_LEGAL_NAME`, `OPERATOR_ADDRESS`, `SUPPORT_EMAIL`, `PRIVACY_EMAIL` | Shown in policies and emails. Placeholders until confirmed. |
| `SAFEPAY_MODE` | `sandbox_local` (default) simulates checkout. `safepay` calls Safepay. Django refuses to start with `DJANGO_DEBUG=0` and `sandbox_local`. |
| `SAFEPAY_API_KEY`, `SAFEPAY_API_BASE`, `SAFEPAY_ENV`, `SAFEPAY_WEBHOOK_SECRET` | Safepay credentials. Check `backend/saas/payments.py` against Safepay's current API docs before going live. |
| `BANK_ACCOUNT_TITLE`, `BANK_NAME`, `BANK_IBAN` | Shown to customers who pay by bank transfer. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | SMTP delivery. In development, emails print to the console. Every email is also kept in the outbox shown in the console. |
| `DB_ENGINE=postgres`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Use PostgreSQL instead of SQLite. Requires `psycopg`. |
| `APP_URL`, `DATA_DIR` | Public URL used in links, and the folder for the SQLite database, uploads and exports. |

## Where each requirement lives (`backend/saas/`)

| Requirement | Implementation |
|---|---|
| FR-01, FR-02, FR-03, FR-07, PR-04 | `services/billing.py`: orders, disclosure snapshots, acceptance records, activation on verified payment. |
| FR-05, NFR-02 | `permissions.py`: org roles plus custom roles, staff roles, and time-limited staff access grants for customer content. |
| FR-06, FR-17, FR-18 | Signed, idempotent Safepay webhook (`views/public.py`), bank-transfer reconciliation, card-number guard (`rules.py`). |
| FR-08, FR-09, PR-03 | Portal and public cancellation. `run_renewals` never charges after a timely cancellation and opens a dispute if a charge slips through. |
| FR-10 – FR-16, PR-01, PR-02 | `services/refunds.py`: voluntary-window flag (flags, never blocks), working-day targets with Pakistan holidays, decision rules, partial-refund calculator. |
| FR-19, FR-20 | `products.py`: record types per product. |
| FR-21 | Public privacy request with email-code verification. Staff decide who controls the data and route the request to the customer. |
| FR-22, FR-23, PR-09 | `services/data.py`: JSON export; deletion runs only for confirmed schedules, respects legal holds, and never touches billing/tax/audit records. |
| FR-25, NFR-09 | `audit.py`: hash-chained audit log. Append-only in the ORM and enforced by database triggers (migration `0002`). |
| FR-24, FR-26 – FR-30 | Tickets and incidents, account restriction with notice, integrations registry, AI notice before enabling, versioned policies with material-change notices, feedback stored separately. |

## Known gaps

These are open business decisions:

- **Safepay recurring payments**: automatic recurring card charges depend on Safepay's capabilities. Renewal currently issues an invoice with a payment link.
- **Retention schedules**: none are seeded. Customer content is kept until counsel confirms a schedule.
- **Placeholders**: plan prices, the tax rate and the policy text are placeholders. They need legal review.
- **MFA**: multi-factor authentication for staff is not implemented yet.
