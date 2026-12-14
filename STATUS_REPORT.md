# TenTrust pre-launch status report

**Date:** 14 December 2026

**Release branch:** `codex/verification-demo-release` (local worktree)

**Owner rule:** Do not push or deploy TenTrust until the release features work locally. The owner later asked to save CreditChek dashboard Production settings before funding; that configuration change is recorded below. Paid provider calls remain disabled.

## Decision

| Target | State | Evidence or blocker |
| --- | --- | --- |
| Local automated checks | **Passing** | 121 backend tests, 8 verification SQL tests, 14 email/auth tests, 9 email SQL tests, 7 payment unit tests, 7 payment SQL tests, backend lint, TypeScript, and production bundle. |
| Full local tenant-to-reviewer walkthrough | **Blocked** | Docker Desktop and local Supabase exhausted available memory on this 8 GB PC before the services became usable. No complete browser walkthrough has run. |
| Real CreditChek Test API | **Partly verified; direct credit blocked** | The dashboard's copied encrypted Test secret matches the ignored local key, and it created a widget sandbox session with HTTP 200. The same key and documented synthetic BVN reached `/v1/credit/advanced`, but that endpoint returned HTTP 400 requesting production keys. The dashboard Credit Insight page also denied access while the app was in Test status and prompted a switch to Live. No live key was used. |
| CreditChek widget and app webhooks | **Production settings saved; app still Test** | The widget dashboard shows Production, the stable Render callback URL, and Live secret key signing, with its webhook off. A separate Apps-level Production endpoint was registered and marked Enabled immediately. Its app remains Test, delivery logs are empty, and the new receiver has not been deployed. No Production delivery or customer verification has been completed. |
| CreditChek direct Identity and Income | **Blocked in Test** | Direct BVN and NIN calls with the documented synthetic identifier and valid Test key both returned HTTP 400 asking for production keys. Income PDF routes rejected the documented `bvn` field; the dashboard's Income and Identity pages denied access in Test mode. No real statement or ID was submitted. |
| Future CreditChek Live integration | **Code prepared locally; real Live response unverified** | The adapter follows the published Advanced endpoint, requires a separate Live secret and production mode, rejects mismatched/failed responses, and claims each case before a billable lookup. Mocked Live contract, consent, encryption, and SQL tests pass. Account entitlement, funding, a consented real Live response, and billing must be checked after the authorized switch. |
| Synthetic demo credit flow | **Code and contract tests passing; browser walkthrough pending** | `ENVIRONMENT=demo` with `CREDITCHEK_CREDIT_ENABLED=false` selects labelled synthetic reports for the published test BVNs. |
| Hosted demo | **Not ready** | Local acceptance is incomplete. The integrated branch has not been pushed or deployed; hosted migrations and configuration remain unchanged. |
| Paid production | **Not ready** | Provider onboarding, live payment and email delivery, retention scheduling, and legal/pricing gates remain open. |

## CreditChek documentation check (14 December 2026)

| Service from the launch plan | Published API contract | TenTrust and account finding |
| --- | --- | --- |
| **Credit Insight: Advanced** | [`GET /v1/credit/advanced`](https://docs.creditchek.africa/nigeria/credit/individuals/advanced/) accepts an 11-digit BVN in the query and the app secret in the `token` header. The documented response combines CRC, First Central, and Credit Registry; the page lists sample BVNs `12345678901` and `98765432101`. | **Implemented behind a disabled flag.** Contract and SQL tests pass. The dashboard is in Test status and its copied encrypted Test key is correct. The direct Test request returned HTTP 400, requesting production keys for that environment. Opening the dashboard's individual Credit Insight page also produced an access-denied notice asking for Live mode. The public page does not specify a separate credit sandbox URL. |
| **Income Insight** | The [PDF upload endpoint](https://docs.creditchek.africa/nigeria/income/uploadpdf/) and [insight endpoint](https://docs.creditchek.africa/nigeria/income/incomeinsights/) document a bank statement PDF, BVN, account details, bank name/code, and an app secret header. The docs describe simulated responses/webhooks using sample BVNs. | **Blocked in Test; not integrated into TenTrust.** Both routes reject the documented `bvn` field, and the dashboard denies Test access. The current employment step uses tenant-supplied evidence and human review. A successful Test response and webhook contract remain unverified. |
| **Identity API** | The documented [BVN](https://docs.creditchek.africa/nigeria/identity/bvnverification/) and [NIN](https://docs.creditchek.africa/nigeria/identity/ninverification/) endpoints use `POST /v1/identity/verifyData` with the identifier in the query and app secret in the `token` header. The NIN sample includes a photo field; this is sample data, not proof that every live response has a photo. | **Direct Test API blocked; not integrated into TenTrust.** Both direct calls reject the Test key and the Identity dashboard denies Test access. Widget sessions for BVN/liveness do work. The present TenTrust identity flow uses Mono or synthetic demo data. |

### Development widget and direct API recheck

- Published a CreditChek **Development** Web SDK setup named `TenTrust Sandbox Verification` in the Test app. The local ignored `backend/.env` contains its Test Widget ID. The first real Test-key `POST /auth/widget-session/token` returned HTTP 200 with `bvn` and `liveness` pending. A later dashboard inspection showed liveness switched off, and a fresh session returned only `bvn` pending. `GET /auth/widget-session/:sessionId` returned `active`. The preview showed the sample BVN form. No actual identity or face verification completed.
- The dashboard builder offered Income, and a session briefly included an `income` service when it was enabled. The [current React SDK guide](https://docs.creditchek.africa/widget/getstarted/webclientside/) explicitly says income and credit modules are unavailable in v2. Income was therefore removed from the published widget, and a local adapter rejects unsupported module lists. Income needs a separate confirmed integration path.
- Direct BVN and NIN Identity calls using the documented Test BVN/NIN `12345678901` both returned HTTP 400, `Invalid key passed. Please use production keys in live environment`. The dashboard's Identity page also showed `Access denied. Please switch app to live mode to use in production` while the app was in Test mode. The same key successfully created widget sessions.
- Both documented Income PDF endpoints returned HTTP 400, `"bvn" is not allowed`, when sent a generated synthetic PDF and the documented `bvn` form field. With `bvn` omitted, the parser rejected a deliberately invalid PDF and the insight route returned HTTP 500. Those latter calls do not establish a supported request contract. The dashboard Income page also denied Test access. No real bank statement, account or personal ID was transmitted.
- The preview's final BVN confirmation displayed a **non-refundable ₦50 charge** while also showing **TEST MODE**. The charge button was not clicked; the preview was closed. CreditChek's sandbox guide says sample numbers do not debit the wallet, but this account's UI gives a conflicting warning, so a completed provider verification remains unproven.

### Dashboard Go Live checklist inspection

Before the Production settings change, the Development widget's **Go Live Checklist** showed **2 of 5 done**. Setup name/app/SDK type was done. The staging webhook test was also done: CreditChek showed “Test event received”, and the local one-shot receiver logged an `sdk.test` event with a signature header. The diagnostic receiver did not validate the signature, so this did not prove production webhook verification. The open items were **Version chosen** (the page displayed Identity BVN, and changing NIN then back to BVN did not update the checklist), **Test session run in Sandbox** (the preview stopped at a non-refundable ₦50 warning), and **Wallet covers one verification** (balance ₦0, about 0 verifications). The wallet page offered a minimum ₦10,000 bank-transfer funding plus ₦50 stamp duty; no transfer was made. The staging webhook was switched off and the temporary tunnel was stopped. CreditChek rejected an empty Callback URL and retained the expired temporary URL in the disabled staging setting.

**Production settings update:** At the owner's request, the widget dashboard was switched to **Production** and saved with Live secret key signing and `https://tentrust-api.onrender.com/api/v1/webhooks/creditchek`. The webhook switch remains **off** because the new handler has not been pushed or deployed. Reloading the dashboard confirmed these settings persisted. The Production checklist displays **1 of 5 done**; the staging webhook test does not count in that view. Wallet funding, a completed preview, a production webhook delivery, and the version item remain open. Switching the dashboard widget did not switch TenTrust's local `.env` or hosted backend to production.

**Apps-level integration:** The app details page still shows **Test** status. The separate Production Webhooks form created endpoint `ep_3ntcgnla0ucq7pdje1serovxelk` for BVN/NIN/vNIN/liveness, Advanced credit, Income Insight, income transactions, and PDF upload. CreditChek marked it **Enabled** on save; the app's Webhook Logs show no deliveries. A unique `whsec_` header secret was generated and stored in ignored `backend/.env.production.local`, then entered in the dashboard without printing it. The backend now supports that secret, but the documented custom-secret header format has not been confirmed by a real delivery. The app was **not** switched to Live because the Render endpoint does not contain this local code yet.

**Hosted API inspection:** Render `tentrust-api` is Live on `LOYERINC/TenTrustTemp:codex/public-demo` at commit `3af0352`, which predates the local webhook route. Its environment lists older `CREDITCHEK_CHECKS_ENABLED` and `CREDITCHEK_MODE` variables; the new `CREDITCHEK_APP_WEBHOOK_SECRET` and `CREDITCHEK_WEBHOOK_ENABLED` variables are absent. The Render service has not been changed. The Apps-level endpoint is Enabled at CreditChek but cannot be relied on until this code, secret, and migrations are deployed and a signed delivery is verified.

The [CreditChek authentication guide](https://docs.creditchek.africa/auth/) confirms server-side secret keys in a `token` header. The [widget guide](https://docs.creditchek.africa/widget/getstarted/serverside/) says its sandbox key can create a session on the same API host; our Test key did so successfully. This validates the key and widget sandbox, **not** direct Credit Insight Test access. The current widget guide also says credit modules are not available in its v2 SDK. Documentation and dashboard menu links establish that products exist, but they do not establish access for this app or a funded commercial contract. Do not enable Income or Identity based on sample responses alone.

## Completed in this local release branch

- Based integration on the newer Render source branch `LOYERINC/TenTrustTemp:codex/public-demo` at `3af0352`, preserving its payment, auth, and screening work. The earlier source snapshot is saved locally as commit `b6820b0`.
- Added the verification API, consent and evidence migrations, both CreditChek credit migrations (including the atomic one-attempt claim), encrypted report handling, admin review route, and tenant verification route.
- Added a signed-in tenant case creation form, a credit consent step with explicit BVN entry, provider availability policy, and neutral handling of a no-record result.
- Restricted the mock review shortcut to explicit localhost development demo mode. Hosted visitors need a real case link.
- Retrieved the CreditChek **Test** secret into the ignored local `backend/.env` only. After the real Test call failed, set `CREDITCHEK_CREDIT_ENABLED=false` locally so the demo uses synthetic data rather than presenting a failing provider check. No key value is in this report or Git.
- Compared the dashboard's encrypted copy action with the local Test key by SHA-256; they match. A Test-key widget session request succeeded with HTTP 200, isolating the failure to the direct credit endpoint rather than the key format. No CreditChek contact or live-key call was made.
- Checked the dashboard Credit Insight flow in Test status. Its individual-report page displayed an access-denied notice directing a switch to Live mode. No report search was submitted and no Live switch was made.
- Updated the CreditChek adapter so a provider HTTP 400 is reported as a provider access/configuration failure, with a regression test.
- Prepared the future Live adapter without contacting the Live API: separate Test and Live secret variables, explicit production-mode and official-URL guard, strict no-record and subject-BVN checks, bureau-count derivation from provider status, and a database claim that blocks duplicate billable lookups after success, no record, or failure. Updated the reviewer status display and the tenant/provider disclosures. The Live switch checklist is in `backend/verification/README.md`.
- Added `backend/scripts/check_creditchek_test.py` for a synthetic-BVN-only probe that prints status metadata and never keys or report data.
- Added `backend/verification/creditchek_widget.py` and `backend/scripts/check_creditchek_widget.py` for guarded Test/Live widget session contracts and a safe local Test probe. The Test and future Live Widget IDs are separate; production cannot select the Test key or Widget ID. The adapter is not exposed as a tenant endpoint until consent, case ownership, persistence, webhook handling and completion have been implemented.
- Ran a one-shot staging webhook test through a temporary tunnel. CreditChek marked the test event received, and the local diagnostic receiver saw the event and a signature header. The staging webhook was then disabled and the tunnel stopped. The diagnostic script is local-only and does not verify signatures or process real customer data.
- Added a local permanent CreditChek webhook route with matching Test/Live key checks, both documented signature formats, a five-minute window for signed deliveries, encrypted idempotent storage, and fail-closed configuration. Four HTTP tests cover delivery, tampering, expiry, wrong keys, duplicates, and disabled mode. It does not complete a tenant case or claim an identity result.
- Integrated Brevo email dispatch and event Edge Functions, Auth email templates, queue tests, and local function configuration from the tested source snapshot. Fixed waitlist public-key parsing exposed by the email tests.
- Recorded the release sequence and gates in `RELEASE_WATERFALL.md`.

## Local check results

| Check | Result |
| --- | --- |
| `python -m unittest discover -s tests` | **122 passed** after the app webhook secret tests |
| `python -m ruff check verification tests/test_verification.py --select E4,E7,E9,F` | **Passed** |
| `node --liftoff-only --no-wasm-tier-up --test scripts/test-verification-db.mjs` | **8 passed**, including the credit request claim and late-write protection |
| `npm run test:email` | **14 passed** after integration |
| `npm run test:email:db` | **9 passed** after integration |
| `npm run test:payments` | **7 passed** earlier on this integrated branch |
| `npm run test:payments:db` | **7 passed** earlier on this integrated branch |
| `node --max-old-space-size=1024 node_modules/typescript/bin/tsc --noEmit` | **Passed** after the disclosure and reviewer-status changes |
| `npm run build` | **Passed** after the disclosure and reviewer-status changes |
| `npm ci --dry-run --offline --ignore-scripts` | **Passed** with the updated lockfile |
| Real CreditChek Test Advanced request | **Failed at provider: HTTP 400 environment/key mismatch** |
| CreditChek Test-key widget session request | **HTTP 200: session created**; the key is valid for the documented widget sandbox |
| Published Development widget Test-key create/read | **Passed**: latest setup has BVN pending; session active; no verification completed. An earlier setup also returned liveness pending. |
| Direct CreditChek Test BVN/NIN Identity | **HTTP 400**: provider requires production key for direct endpoint |
| Income Test PDF endpoints | **HTTP 400** with documented `bvn` field; dashboard denies Test access |
| `python -m unittest tests.test_creditchek_widget -v` | **4 passed** |
| CreditChek dashboard individual Credit Insight in Test status | **Access denied; prompted Live mode** before any report search |
| CreditChek staging webhook test | **Passed delivery only**: dashboard marked it received; local receiver logged `sdk.test` and a signature header; signature validation not implemented |
| Permanent CreditChek webhook HTTP tests | **4 passed**: encrypted receipt, duplicate event hash, tamper/expiry/key rejection, disabled mode |
| Disposable local Supabase and browser walkthrough | **Not completed: insufficient available RAM** |

The verification SQL tests use an embedded database and verify consent locks, audit, row permissions, revocation purge, and credit migration behavior. They do not replace a running local Supabase, auth, storage, and browser walkthrough.

## Remaining waterfall gates

1. **Local environment:** Run disposable Supabase with enough free memory to complete tenant sign-in, case creation, consent, demo identity OTP `123456`, selfie, credit, employment/address, reviewer evidence, and human decision. Record both successful and no-record credit paths.
2. **CreditChek Test contract:** The present dashboard and public Advanced page do not expose a working direct Credit Insight Test route: the dashboard denies Test access, and the API rejects the valid Test key. If CreditChek adds or enables a supported Test route, repeat the synthetic BVN probe and verify encrypted persistence and reviewer decryption. Keep the synthetic demo adapter active until that route works; do not substitute a live key or switch the app to Live to pass this gate. No provider message was sent.
   - For **widget identity/liveness**, finish a no-charge Test verification and confirm the session reaches `completed` using the server API. The Development widget is configured, but the preview warns of a non-refundable charge at the final step. Then design the TenTrust consented case binding, encrypted profile/photo storage, webhook verification and retention before putting the widget into the tenant flow.
   - For **Income Insight and direct Identity**, obtain a CreditChek supported Test contract or account entitlement that accepts the Test key. The published Income request docs conflict with the observed `bvn` validation. Keep these direct calls disabled in TenTrust until a successful synthetic response and webhook contract can be tested; do not use Live to bypass the Test gate.
3. **Other release features:** Exercise email delivery and webhook handling against a disposable local stack; unit and SQL queue tests now pass. Verify payments, existing `/verify` screening, admin operations, and mobile paths in the local walkthrough.
4. **Hosted demo, only after local acceptance:** Confirm Vercel's source branch, inspect hosted migration history, apply missing migrations (including `202612140002_creditchek_request_claim.sql`), set Render demo variables, seed reviewer/property links, deploy the same reviewed commit to Render and Vercel, and run a hosted walkthrough.
5. **Paid production, after hosted demo:** Complete Mono KYB/photo checks, authorized Paystack live webhook and reconciliation, CreditChek Live Advanced entitlement/funding/pricing and a consented first Live report with billing reconciliation, CreditChek Income/Identity contracts if those products are selected, Brevo sender and inbox/bounce tests, retention scheduling, and legal/pricing review. The current Live code tests cannot prove the account's Live access before that future check.

**Production state:** The CreditChek widget was set to Production with its own delivery off. The separate Apps-level Production endpoint is Enabled, but the app remains Test and has no delivery logs. No source push, Render/Vercel deployment, hosted Supabase migration, paid provider call, or payment switch was made during this work.
