# TenTrust release waterfall

Updated: 14 December 2026. This plan follows the owner's rule: complete local acceptance before pushing any release code to a production branch or changing hosted services.

| Phase | Exit gate | State |
| --- | --- | --- |
| 1. Baseline | Identify the live Render and Vercel sources, preserve their newer changes, and commit the working source snapshot. | Render source confirmed as `LOYERINC/TenTrustTemp:codex/public-demo` at `3af0352`; source snapshot committed locally as `b6820b0`. Vercel source still needs confirmation. |
| 2. Integration | Add verification code and migrations on top of the live branch without replacing existing payment, auth, or screening paths. | Complete locally on branch `codex/verification-demo-release`, including separate CreditChek Live key configuration, strict response handling, and an atomic credit request claim. No push. |
| 3. Local acceptance | Backend and database tests pass; TypeScript and production bundle build; tenant and reviewer flows work against a disposable local database; direct CreditChek credit succeeds with a Test key and synthetic fixture. | Automated checks pass. Full browser walkthrough is blocked by local memory during Docker startup. The Test key creates widget sandbox sessions, but Advanced credit rejects it with an environment mismatch response; the dashboard also denies Credit Insight access in Test status. |
| 4. Hosted demo | Apply only reviewed missing migrations, configure demo secrets and reviewer/property setup, deploy the same commit to both hosts, then complete one hosted walkthrough. | Blocked by Phase 3. |
| 5. Paid production | Provider onboarding, live payment and email delivery, retention scheduling, and legal/pricing approval are complete and evidenced. | Pending provider and owner actions. |

## Local acceptance evidence

- Backend `python -m unittest discover -s tests`: 113 passed after the latest integration edits.
- Backend verification lint (`ruff`, selected error and undefined-name rules): passed.
- Verification database `node --liftoff-only --no-wasm-tier-up --test scripts/test-verification-db.mjs`: 8 passed after the latest integration edits.
- Payment unit tests: 7 passed. Payment database tests: 7 passed.
- Email/auth unit tests: 14 passed. Email queue database tests: 9 passed after integrating Brevo Edge Functions and templates onto the live branch.
- TypeScript `tsc --noEmit` and `npm run build`: passed after the latest integration edits.
- The tenant verification page now creates a case for a signed-in tenant before consent. The case can be revisited at `/verification?case=<id>`.
- Docker-backed local Supabase startup was stopped twice after free system memory fell below 0.6 GB. The second attempt stopped before the Docker engine became ready. No hosted database was changed.
- The Test secret is stored only in the ignored worktree `backend/.env`. Its dashboard encrypted-copy value matches the local key, and a documented widget sandbox session call returned HTTP 200. A direct Advanced credit call with CreditChek's published synthetic BVN returned HTTP 400, requesting production keys for that environment. The dashboard's individual Credit Insight page also denied access in Test status and prompted Live mode before any report search. The local `CREDITCHEK_CREDIT_ENABLED` flag is therefore off and the clearly labelled synthetic demo provider remains active. The public credit page gives no separate Test URL; this gate requires a supported direct Test path. No provider contact, report search, or live-key call was made.
- Future Live mode is locally prepared: a separate `CREDITCHEK_LIVE_SECRET_KEY` is selected only in production, with an explicit mode and official-URL guard. The adapter rejects provider errors and wrong-BVN reports; the database grants one atomic lookup claim per case to prevent repeat billable calls. The real Live response, account entitlement, funding, and pricing remain unverified until an authorized Live check. The exact switch and rollback steps are in `backend/verification/README.md`.

## Hosted demo order after Phase 3

1. Confirm the actual Vercel production branch and build variables, then review the diff against the live commit.
2. Inspect hosted migration history. Apply only missing migrations in order, including both CreditChek migrations; account for the two November migrations previously applied manually without history bookkeeping.
3. Verify Render `ENVIRONMENT=demo`, stable encryption/pepper/job secrets, `CREDITCHEK_TEST_MODE=true`, and test-only provider/payment settings. Keep live provider and payment switches off.
4. Confirm a verified reviewer membership and trusted `verification_property_links` mapping. Configure the authenticated retention job.
5. Deploy the same reviewed commit to Render and Vercel. Check health, sign-in, consent, identity, selfie, Credit Insight, employment/address, reviewer evidence, and human decision.

## Paid production gates

- Mono business KYB and photo-bearing NIN responses confirmed with authorized live Lookup access.
- Paystack live keys authorized, webhook and reconciliation verified without a test/live mode mix.
- CreditChek Income/Identity API entitlement, contract, and pricing confirmed before enabling those paid checks.
- CreditChek Live Advanced entitlement, funding, pricing, and a consented first report with encrypted persistence and billing reconciliation confirmed before enabling routine Live checks.
- Brevo sender, Auth SMTP, Edge Functions, webhook, queue, inbox delivery and bounce handling verified before enabling sends.
- Retention schedule installed and observed, and legal/pricing copy approved for the actual provider data and decision process.

No production deployment or database migration is authorized by a passing unit test alone; Phase 3 requires a real local workflow and all release-specific checks above.
