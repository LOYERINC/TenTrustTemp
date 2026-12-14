# Brevo email and admin operations

For the latest completed setup steps and remaining work, see the [project setup status](README.md). This document is the technical deployment procedure, not a record that every hosted step has been completed.

## What is implemented

Supabase Auth owns confirmation, magic-link and password-recovery tokens. Brevo SMTP delivers those messages. Waitlist welcomes and completed-report notices are queued atomically by Postgres triggers and sent through the Brevo API by a scheduled Edge Function. Render serves protected admin monitoring and retry endpoints. Vercel remains the frontend and waitlist entrypoint.

Sending is **paused by default**. No production migration, credential change, membership grant, historical backfill, or real inbox test is performed by building this code.

## Required owner inputs

- The existing Brevo-verified sender email; display name defaults to `TenTrust`.
- A Brevo **API key** for the dispatcher and a separate **SMTP key/login** for Supabase Auth. Do not interchange them.
- Two independent long random secrets: `EMAIL_DISPATCH_SECRET` and `BREVO_WEBHOOK_TOKEN`.
- The confirmed Supabase user UUID for each initial administrator.
- Owner-controlled Gmail and Outlook inboxes for confirmation, recovery, welcome, and report smoke tests.
- Access to Supabase project configuration and the Brevo account. Confirm the verified domain's DNS and transaction-email sending permissions in Brevo before enabling delivery.

Do not put any of these secrets into `VITE_*` variables or commit an actual secrets file.

## Deployment order

1. Apply all pending migrations, including `supabase/migrations/202610220001_email_operations.sql`, through the project's normal reviewed migration workflow. Existing waitlist members are not enqueued by the migration. Historical payments acquire `mode=unknown`; do not infer live revenue from them.
2. Deploy the Render backend and Vercel frontend from the same reviewed commit. The backend no longer sends inline Resend messages; the database trigger must exist first. Existing `RESEND_API_KEY` and `SCREENING_NOTIFICATION_FROM_EMAIL` are unused and can be removed from Render.
3. Copy `supabase/functions/.env.example` to an ignored local file and populate it securely. Set hosted function secrets using `supabase secrets set --project-ref PROJECT_REF --env-file PATH_TO_IGNORED_FILE`. Hosted Supabase provides its own URL and service-role key.
4. Deploy `email-dispatch` and `email-events` with `supabase functions deploy NAME --project-ref PROJECT_REF`. Their `verify_jwt=false` configuration allows non-user callers, but **both enforce their own dedicated Bearer secret**. Never remove this application authentication.
5. In Brevo, configure a transactional webhook to `https://PROJECT_REF.supabase.co/functions/v1/email-events` with Bearer authentication equal to `BREVO_WEBHOOK_TOKEN`. Subscribe to sent/request, delivered, deferred, soft bounce, hard bounce, blocked, invalid, error, spam, and unsubscribed. Opens/clicks are intentionally ignored. Do not put the secret in the URL. Sender configuration and API sending use Brevo's `/v3/smtp/email` endpoint.
6. In Supabase Vault, securely create `tentrust_project_url` (project HTTPS URL) and `tentrust_email_dispatch_secret` (same value as `EMAIL_DISPATCH_SECRET`). Run `supabase/operations/schedule_emails.sql` to install the named one-minute job. It only invokes the worker if sending is enabled and jobs are due or leases expired. A repeat run replaces the named schedule.
7. Bootstrap admin membership using a confirmed user's UUID, never an email substring or public profile role:

```sql
-- Replace the UUID placeholder; this inserts nothing if the account is unconfirmed.
insert into public.admin_memberships(user_id)
select id from auth.users
where id = 'REPLACE_WITH_CONFIRMED_USER_UUID'::uuid and email_confirmed_at is not null
on conflict(user_id) do update set active=true;
```

Sign in normally and open `/admin`. Public signup cannot select Admin. Existing editable `user_metadata.role=admin` confers no access; membership is checked on every backend request, including retries. Revoke access with `update public.admin_memberships set active=false where user_id=...` through the owner workflow; there is no public membership-management endpoint.

## Supabase Auth and Brevo SMTP

In hosted Supabase Authentication settings:

- Set Site URL to `https://www.tentrust.com.ng`. Allow the exact production `/auth/callback` and `/auth/reset-password` redirect URLs. Add explicit development origins only as needed; do not use unrestricted production wildcards.
- Enable email confirmation and use a password minimum of at least eight characters. Keep appropriate production send-frequency and rate limits for the Brevo account's allowance.
- Enable custom SMTP. Use the host/login shown in Brevo's SMTP settings, normally `smtp-relay.brevo.com`, port `587` with STARTTLS, the Brevo SMTP key as password, and the verified sender address/name. An API key is not an SMTP password.
- Set these **exact subjects** and copy the corresponding template bodies into Supabase. The subjects classify authentication webhook events:

| Template | Subject | Source |
| --- | --- | --- |
| Confirm signup | Confirm your TenTrust email | `supabase/templates/confirmation.html` |
| Reset password | Reset your TenTrust password | `supabase/templates/recovery.html` |
| Magic link | Your TenTrust sign-in link | `supabase/templates/magic_link.html` |

The checked-in `supabase/config.toml` configures the same templates for local Supabase. It does not automatically update a hosted project's SMTP settings. Disable Brevo click tracking/link rewriting for authentication mail so token links are not modified. Do not send a second app-generated confirmation email.

The Forgot password action now requests a recovery email. The recovery screen requires an emailed token and verifies the resulting session with Supabase before accepting a new password. After saving, it signs out the recovery session. Confirmation and existing implicit token links are also supported; invalid/expired links offer a new sign-in/recovery entrypoint. Report destinations are preserved through sign-in using a same-origin dashboard-only return path.

## Enable sending and historical welcomes

First ensure only owner-controlled smoke-test jobs are due. While paused, new real signups also queue normally. Inspect the queue before enabling; enabling processes **all** due unsuppressed jobs, not just smoke tests.

```sql
select kind,state,count(*) from public.email_jobs group by kind,state;
-- Owner can defer non-test queued jobs before the smoke test if necessary.
-- Enable after confirming sender, API, webhook and SMTP configuration:
update public.email_runtime set enabled=true where id;
```

Complete Gmail/Outlook confirmation and recovery, then test new waitlist welcomes and a completed report. Verify the report link requires landlord authentication and does not expose identity numbers or income information. Verify `sent` becomes `delivered` after Brevo's authenticated event.

After smoke tests, release existing-member welcomes once:

```sql
select public.backfill_waitlist_emails();
```

This returns the number enqueued, uses the same event key as new signups, and can be rerun safely without duplicating welcomes. Sending is capped at twenty jobs per minute invocation, with five concurrent requests. Brevo throttling queues bounded retries; account quotas can extend delivery beyond a minute. No marketing campaign, tenant invitation or payment receipt is added.

## Monitoring, retries and rollback

`/admin` has paginated Users, Waitlist, Payments, Screenings and Emails tables, search and status/date filters, and a payment-mode filter. Summaries refresh every minute while visible. Live revenue is **gross verified paid NGN** from live-mode records; test and unknown mode are shown separately. Fees/refunds are not inferred. Raw identity documents, credit reports and recovery tokens are excluded.

App jobs distinguish `queued`, `sending`, `sent`, `delivered`, `failed`, `unknown`, and `suppressed`. A provider acknowledgement means sent, not delivered. Expired leases, ambiguous transport failures, 5xx responses and missing acknowledgements become unknown. A later authenticated provider event can reconcile the state. Inspect Brevo's transactional logs before any operator-driven correction; do not blindly requeue unknown jobs.

Explicit rate-limit rejections retry after 1, 5, 15, then 60 minutes, up to five sends per cycle. The dashboard permits manual retries only for confirmed rejections (`rate_limited`, `configuration_error`, `provider_rejected`) after a reason is provided; the server rechecks eligibility atomically and audits both accepted and rejected attempts. Delivered, uncertain, suppressed, bounced and auth messages cannot be retried there. Hard bounce, spam, blocked, invalid-address and unsubscribe events suppress future queued mail to that address. There is no suppression-removal UI.

Auth messages appear only after an accepted Brevo event with a recognized template subject. They have no app queue attempt history, and this release does not reconstruct earlier provider logs. Request new auth links through Supabase's user-facing flow.

Pause/rollback without deleting history:

```sql
update public.email_runtime set enabled=false where id;
-- Optional: stop invoking the dispatcher entirely.
select cron.unschedule(jobid) from cron.job where jobname='tentrust-email-dispatch';
```

Already submitted messages may still deliver; keep the authenticated webhook running to record outcomes. Retain the additive database schema and triggers when rolling back UI. **Do not redeploy the old inline Resend sender while these triggers are active**, because it could produce duplicate notices.

## Verification commands

```text
npm run test:email
npm run test:email:db
npm run lint
npm run build
cd backend
python -m unittest discover -s tests -v
```

The database suite runs every migration against isolated PGlite Postgres with synthetic auth records. It covers RLS and execute grants, explicit/backfill deduplication, report transitions, disjoint claims, lease expiry, webhook races/order, retry history/audit, live-revenue exclusions, and rollback atomicity. A single embedded database serializes concurrent commands; this verifies disjoint claims but is not a substitute for a multi-connection staging load test. Provider unit tests cover acceptance versus delivery, escaped templates, authentication, and ambiguous failures. Real SMTP/inbox verification requires the owner inputs above.
