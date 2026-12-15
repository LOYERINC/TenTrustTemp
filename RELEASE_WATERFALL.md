# TenTrust release waterfall

Updated: 15 December 2026. Local demo acceptance is complete. The owner authorized a hosted demo release, followed by live-service work only after the hosted walkthrough and provider gates pass.

| Phase | Exit gate | State |
| --- | --- | --- |
| 1. Baseline | Identify the live Render and Vercel sources, preserve their newer changes, and commit the working source snapshot. | Render follows `LOYERINC/TenTrustTemp:codex/public-demo` at `3af0352`; Vercel production follows `jaisleek/TenTrust:main` at `ac4b2ad`, which has the same tree as the Render base. |
| 2. Integration | Add verification code and migrations on top of the live branch without replacing existing payment, auth, or screening paths. | Complete at `e3977cc` on `codex/verification-demo-release`, pushed to the LOYERINC fork. Draft PR [#22](https://github.com/jaisleek/TenTrust/pull/22) targets Vercel's source repo. |
| 3. Local acceptance | Unit, SQL integration and regression checks pass; TypeScript and production bundle build; tenant, reviewer, and landlord flows work against a disposable local database. | **Passed for demo mode.** Full desktop and 390 px tenant browser walkthroughs, reviewer decisions, landlord summary, both synthetic credit outcomes, and property invitation link passed. Direct CreditChek Test APIs remain a separate provider gate; the Test key creates widget sessions but Advanced credit rejects it. |
| 4. Hosted demo | Apply only reviewed missing migrations, configure demo secrets and reviewer/property setup, deploy the same commit to a demo API and preview frontend, then complete one hosted walkthrough. | **In progress.** Draft PR #22 has a passing Vercel preview at `361098e`, but its verification page reports the service unavailable. The existing Render API is still in production/live-payment mode. The current Supabase dashboard accounts (`jaisleek` and `LOYERINC`) do not contain the TenTrust project; the owner account is unknown, so hosted migration history remains inaccessible. Render and Vercel production deployments are unchanged. |
| 5. Paid production | Provider onboarding, live payment and email delivery, retention scheduling, and legal/pricing approval are complete and evidenced. | Pending provider and owner actions. |

## Local acceptance evidence

- Backend `python -m unittest discover -s tests`: 126 passed on 15 December.
- Backend verification lint (`ruff`, selected error and undefined-name rules): passed.
- Verification database `node --liftoff-only --no-wasm-tier-up --test scripts/test-verification-db.mjs`: 8 passed after the latest integration edits.
- Payment unit tests: 7 passed. Payment database tests: 7 passed.
- Email/auth unit tests: 14 passed. Email queue database tests: 9 passed after integrating Brevo Edge Functions and templates onto the live branch.
- TypeScript `tsc --noEmit` and `npm run build`: passed after the latest integration edits.
- The tenant verification page now creates a case for a signed-in tenant before consent. The case can be revisited at `/verification?case=<id>`.
- Reduced local Supabase started with Auth, REST, Storage and all 14 migrations. Synthetic desktop and 390 px mobile tenant submissions, reviewer checks, landlord summary and consent controls passed through the browser. Local containers were stopped after testing to free memory. No hosted database was changed.
- The Test secret is stored only in the ignored worktree `backend/.env`. Its dashboard encrypted-copy value matches the local key, and a documented widget sandbox session call returned HTTP 200. A direct Advanced credit call with CreditChek's published synthetic BVN returned HTTP 400, requesting production keys for that environment. The dashboard's individual Credit Insight page also denied access in Test status and prompted Live mode before any report search. The local `CREDITCHEK_CREDIT_ENABLED` flag is therefore off and the clearly labelled synthetic demo provider remains active. The public credit page gives no separate Test URL; this gate requires a supported direct Test path. No provider contact, report search, or live-key call was made.
- Future Live mode is locally prepared: a separate `CREDITCHEK_LIVE_SECRET_KEY` is selected only in production, with an explicit mode and official-URL guard. The adapter rejects provider errors and wrong-BVN reports; the database grants one atomic lookup claim per case to prevent repeat billable calls. The real Live response, account entitlement, funding, and pricing remain unverified until an authorized Live check. The exact switch and rollback steps are in `backend/verification/README.md`.

## Hosted demo order after Phase 3

1. **Done:** The owner authorized the reviewed fork PR preview in Vercel; commit `361098e` built successfully. Vercel production remains on `jaisleek/TenTrust:main` until a separate merge/promotion.
2. Find the GitHub account that owns Supabase project `elsvzazxshrqzwtuappy` and sign in. Inspect hosted migration history. Apply only missing migrations in order, including both CreditChek migrations; account for the two November migrations previously applied manually without history bookkeeping.
3. Configure a separate demo API for the preview. The existing Render API currently reports `ENVIRONMENT=production`, `demo=false`, and `payment_mode=live`; do not use it as the demo service. Set stable encryption/pepper/job secrets, `CREDITCHEK_TEST_MODE=true`, and test-only provider/payment settings on the demo API. Keep live provider and payment switches off.
4. Confirm a verified reviewer membership and trusted `verification_property_links` mapping. Configure the authenticated retention job.
5. Deploy the reviewed backend commit to the demo API, point the Vercel preview at it, and check health, sign-in, consent, identity, selfie, Credit Insight, employment/address, reviewer evidence, and human decision.

## Paid production gates

- Mono business KYB and photo-bearing NIN responses confirmed with authorized live Lookup access.
- Paystack live keys authorized, webhook and reconciliation verified without a test/live mode mix.
- CreditChek Income/Identity API entitlement, contract, and pricing confirmed before enabling those paid checks.
- CreditChek Live Advanced entitlement, funding, pricing, and a consented first report with encrypted persistence and billing reconciliation confirmed before enabling routine Live checks.
- Brevo sender, Auth SMTP, Edge Functions, webhook, queue, inbox delivery and bounce handling verified before enabling sends.
- Retention schedule installed and observed, and legal/pricing copy approved for the actual provider data and decision process.

Local acceptance authorizes preparation of a hosted demo. Do not promote the draft PR, switch the CreditChek app to Live, or enable paid provider calls until hosted and provider-specific gates pass.
