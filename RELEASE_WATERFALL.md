# TenTrust release waterfall

Updated: 15 December 2026. Local demo acceptance is complete. The owner authorized a hosted demo release, followed by live-service work only after the hosted walkthrough and provider gates pass.

| Phase | Exit gate | State |
| --- | --- | --- |
| 1. Baseline | Identify the live Render and Vercel sources, preserve their newer changes, and commit the working source snapshot. | Render follows `LOYERINC/TenTrustTemp:codex/public-demo` at `3af0352`; Vercel production follows `jaisleek/TenTrust:main` at `ac4b2ad`, which has the same tree as the Render base. |
| 2. Integration | Add verification code and migrations on top of the live branch without replacing existing payment, auth, or screening paths. | Complete at `e3977cc` on `codex/verification-demo-release`, pushed to the LOYERINC fork. Draft PR [#22](https://github.com/jaisleek/TenTrust/pull/22) targets Vercel's source repo. |
| 3. Local acceptance | Unit, SQL integration and regression checks pass; TypeScript and production bundle build; tenant, reviewer, and landlord flows work against a disposable local database. | **Passed for demo mode.** Full desktop and 390 px tenant browser walkthroughs, reviewer decisions, landlord summary, both synthetic credit outcomes, and property invitation link passed. Direct CreditChek Test APIs remain a separate provider gate; the Test key creates widget sessions but Advanced credit rejects it. |
| 4. Hosted demo | Apply migrations to a separate demo database, configure demo secrets and reviewer/property setup, deploy a demo API and website, then complete one hosted walkthrough. | **In progress.** All 14 migrations and schema checks passed on the TenTrust Demo Supabase project. The separate Free Render demo API and website are live at commit `8717d29`. The demo service key is configured server-side; live `/api/ready` returned HTTP 200 and `database=connected`. Reviewer sign-in and the hosted walkthrough remain pending. Existing production services and database are unchanged. |
| 5. Paid production | Provider onboarding, live payment and email delivery, retention scheduling, and legal/pricing approval are complete and evidenced. | Pending provider and owner actions. |

## Local acceptance evidence

- Backend `python -m unittest discover -s tests`: 129 passed after the database readiness check on 15 December.
- Backend verification lint (`ruff`, selected error and undefined-name rules): passed.
- Verification database `node --liftoff-only --no-wasm-tier-up --test scripts/test-verification-db.mjs`: 8 passed after the latest integration edits.
- Payment unit tests: 7 passed. Payment database tests: 7 passed.
- Email/auth unit tests: 15 passed, including invitation-link validation. Email queue database tests: 9 passed after integrating Brevo Edge Functions and templates onto the live branch.
- TypeScript `tsc --noEmit` and `npm run build`: passed after the latest integration edits.
- The tenant verification page now creates a case for a signed-in tenant before consent. The case can be revisited at `/verification?case=<id>`.
- Reduced local Supabase started with Auth, REST, Storage and all 14 migrations. Synthetic desktop and 390 px mobile tenant submissions, reviewer checks, landlord summary and consent controls passed through the browser. Local containers were stopped after testing to free memory. These local tests did not use a hosted database.
- The Test secret is stored only in the ignored worktree `backend/.env`. Its dashboard encrypted-copy value matches the local key, and a documented widget sandbox session call returned HTTP 200. A direct Advanced credit call with CreditChek's published synthetic BVN returned HTTP 400, requesting production keys for that environment. The dashboard's individual Credit Insight page also denied access in Test status and prompted Live mode before any report search. The local `CREDITCHEK_CREDIT_ENABLED` flag is therefore off and the clearly labelled synthetic demo provider remains active. The public credit page gives no separate Test URL; this gate requires a supported direct Test path. No provider contact, report search, or live-key call was made.
- Future Live mode is locally prepared: a separate `CREDITCHEK_LIVE_SECRET_KEY` is selected only in production, with an explicit mode and official-URL guard. The adapter rejects provider errors and wrong-BVN reports; the database grants one atomic lookup claim per case to prevent repeat billable calls. The real Live response, account entitlement, funding, and pricing remain unverified until an authorized Live check. The exact switch and rollback steps are in `backend/verification/README.md`.

## Hosted demo order after Phase 3

1. **Done:** Signed into the Supabase account that owns `elsvzazxshrqzwtuappy`; its production data was left untouched. Created the separate TenTrust Demo project `whaihcxjuhbkoannmdcv`, applied all 14 migration files in order through SQL Editor, and checked the resulting credit functions, columns, and RLS. SQL Editor did not register migration history; reconcile it before later CLI migrations.
2. **Done:** Built [demo API](https://tentrust-demo-api.onrender.com/api/health) and [demo website](https://tentrust-demo-web.onrender.com/verification) on separate Free Render services from the reviewed fork branch. Health reports demo mode and payments unconfigured. Website routing, public policy, and CORS work. Existing production Render/Vercel services remain unchanged.
3. **Done:** Retrieved the new project's `sb_secret_` key after Supabase maintenance and stored it as `SUPABASE_SERVICE_ROLE_KEY` on the separate demo API. The backend accepts new keys via `apikey` without the legacy JWT bearer header. No key went into the frontend or Git. Live `/api/ready` confirms the API can query the demo database without exposing tenant rows.
4. **In progress:** The `info@tentrust.com.ng` reviewer user is confirmed and has an active reviewer membership. Its invitation initially landed at `/#`; the site now routes future invite fragments to password setup, and the recovery link reaches the correct screen. Confirm that reviewer sign-in works with a newly chosen private password. Then create synthetic tenant and landlord accounts and a trusted `verification_property_links` mapping. Configure the authenticated retention job.
5. Run the hosted tenant → consent → synthetic identity/credit → evidence → reviewer decision → landlord summary walkthrough. The existing Vercel Preview cannot be updated without a one-time code sent to an email account the owner cannot access, so the separate Render website is the demo frontend.

## Paid production gates

- Mono business KYB and photo-bearing NIN responses confirmed with authorized live Lookup access.
- Paystack live keys authorized, webhook and reconciliation verified without a test/live mode mix.
- CreditChek Income/Identity API entitlement, contract, and pricing confirmed before enabling those paid checks.
- CreditChek Live Advanced entitlement, funding, pricing, and a consented first report with encrypted persistence and billing reconciliation confirmed before enabling routine Live checks.
- Brevo sender, Auth SMTP, Edge Functions, webhook, queue, inbox delivery and bounce handling verified before enabling sends.
- Retention schedule installed and observed, and legal/pricing copy approved for the actual provider data and decision process.

Local acceptance authorizes preparation of a hosted demo. Do not promote the draft PR, switch the CreditChek app to Live, or enable paid provider calls until hosted and provider-specific gates pass.
