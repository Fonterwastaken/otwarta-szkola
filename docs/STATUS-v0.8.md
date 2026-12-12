# Skedio v0.8 — status on 2026-12-12

**Synthetic preview / engineering staging only. No real school data. No production authorization. No remote commit or deployment.**

## Implemented in this release
- Curriculum: teacher-specific, assignment-scoped topics with order and planned hours, versioned updates and archive; optional link on a realized lesson, progress calculated from actual lesson records. Historical lesson topic text remains separate. Current-year curriculum included in snapshot and reset for new year. Director sees progress; unrelated teachers/families do not see the curriculum workspace.
- Custom forms: director-defined schemas with 1–6 text/yes/no fields, required flags and audience; secretary, director, or sequential secretary → director routing. Submission keeps an immutable schema snapshot; decisions versioned, rejection requires a reason. Disable prevents new submissions, not handling existing ones. In-app notifications for the relevant stage; not legal e-delivery. Earlier stage sees its request; later stage sees it only after forwarding.
- Guardian access: secretary can grant/remove explicit pupil linkage with a documented reason and current school revision. Affected account sessions revoked and SQLite demo drafts removed. Current educational projection, requests, appointments and documents filtered by current linkage. Previously delivered messages are not erased; no historical date-bound guardianship or legal majority automation. Verify identity and legal authority outside application. Teacher roster scope follows actual teaching assignments and non-cancelled current-day substitutions.
- Documentation: secretary creates explicitly unofficial drafts; director publishes/withdraws with version check and audit; family sees only shared current documents; in-app update notification. Not official certificates, signatures or MEN XML.
- Planning: optimize one group while preserving other groups' times, rooms and explicit locks, same published cycle only. Bounded backtracking fallback now supports fixed lessons and independent hard-constraint validation. Not optimality proof, not CP-SAT benchmark. Transfer activation rejects future substitutions and remaps locks on plan version changes; complex transfer/admission history still open.
- Attachments: TXT remains default. Optional PDF/DOCX/XLSX (200 KiB each, 3 files per message) requires explicit `SKEDIO_SCAN_BINARY=1` plus ClamAV executable and clean scan. PDF signature/EOF, Office ZIP size/count/type and active-content checks; digest on download and participant authorization. Fail closed if scanner missing, fails, times out or rejects. Scanner success mocked in tests; no actual ClamAV installed. No claim that a structurally valid file or scan guarantees safety, no production object store/quarantine. Do not enable on unreviewed public host.
- UI: integrated within existing tools, lesson dialog, formalities and documents; corrected required-field bug identified in Chromium; shell cache revision incremented.

## Verification
90 tests discovered in local suite, 85 passed, 5 skipped including DOM. Separate real Chromium DOM test passed: 86 distinct passing tests, 4 blocked/optional. Ten new backend tests; 52 desktop and 51 mobile route checks, new curriculum/custom form/two-stage approval/document publication flows. DOM harness uses test HTTP transport, not native network/cookie/CSP/service-worker coverage. JS syntax checks passed. Synthetic 800-pupil schedule witness still validates (not solver execution). Full gate exits 2: OR-Tools, psycopg, PostgreSQL DSN unavailable. Real ClamAV and IdP not verified. GitHub installed repository search empty. MEN package official listing confirmed, direct attachment access and download failed. No launch.

## Remaining work, not closed
- Full normalization, granular writes/projections, SSE, production app server, versioned schema migrations and separate DB roles, PostgreSQL and CP-SAT integration testing, real IdP/MFA/passkeys, native browser/network, scale/load and security testing.
- Historical date-bound enrollment and guardian links, complex mid-week admission/departure/transfer, partial exemptions and exceptional classifications; comprehensive organization/payroll and specialized school profiles.
- Official MEN mapping, XSD/XSLT verification, grade sheets/certificates, legally required archive/signature and legal review. Source: https://www.gov.pl/web/edukacja/dzienniki-elektroniczne, official package URL https://www.gov.pl/attachment/d7af3eb3-f8ba-4e8a-94bd-2e8f2f8b5c0b (not obtained).
- Encrypted approved-device offline storage/conflict resolution, external Web Push with queue/retries/quiet hours, production file quarantine/storage and scanner verification; real backup/PITR restoration, retention and monitoring.
- Rights-holder license approval, GitHub access, CI and public HTTPS hosting, security review. Pilot needs named operator, school agreement, DPIA, independent audit and real migration acceptance. SIO/RSPO, national identity and mObywatel require formal access. See RELEASE_GATES.md.

Earlier status history follows.

# Skedio v0.7 — current implementation status

**Synthetic demonstration / engineering staging only. No real student data. No production authorization.** Incremental changes, not a rewrite. See `RELEASE_GATES.md` for exact remaining work and `API.md` for new commands.

- Engineering: snapshot-based diff writes remove duplicate per-table reads; single-record active-user check and lightweight revision endpoint avoid unnecessary whole-school reads; read-only commands no longer take the SQLite write lock; PostgreSQL write path uses existing tenant row lock instead of process-global command lock (not tested on PostgreSQL). Tenant/position indexes, SQLite WAL, bounded HTTP workers and socket timeout. Full normalized model, granular writes/projections, SSE and production app server remain open.
- Product: grade retakes preserve original records, one retake per original, version-checked corrections; configurable subject thresholds and retake counting rules frozen on new records. Grade creation checks actual assignment roster and active pupil. Atomic batch lesson saves and multiple justifications. Unequal A/B requirements, simple capacity diagnostics, comparable plan metrics, organization preview, load-aware substitution heuristic. Suggested assessment dates are based on pupil load, not a guarantee of feasibility. Conservative pupil departure preserves old records, rejects current-week documentation, pending requests/drafts/transfer and later plan; complex cases are not supported.
- UX: controls integrated in existing roles, grade retake action, policy and A/B dialogs, comparison of two generated variants of same revision/cycle, inbox search, Ctrl/Cmd+K, arrow navigation in bulk grade input, explicit attendance in batch lesson dialog. Logout attempts to flush synthetic drafts before revocation. No actual encrypted offline storage for school data or external push.
- Release: `API.md`, `RELEASE_GATES.md`, existing deployment guides. The actual MEN package (20260904_dzienniki.zip) is still listed at https://www.gov.pl/web/edukacja/dzienniki-elektroniczne; download failed (DNS). No new official document mapping. GitHub installed repository search still empty for otwarta-szkola; no remote commit or CI. OR-Tools/psycopg installation failed; no PostgreSQL DSN or real IdP. Native browser attempts blocked by administrator policy. No actual deployment or independent audit.

Final evidence: 80 discovered, 75 passed in local suite, 5 skipped including DOM; the separate Chromium DOM harness passed, leaving 76 distinct tests passed and 4 unavailable/blocked. 13 v0.7 regression tests passed. Chromium DOM navigated 52 desktop and 51 mobile routes. Native browser attempts failed by environment policy. Local load smoke: 6 workspaces, 108 requests, no errors or cross-workspace grade leakage; not a production benchmark. One combined run timed out; independent reruns passed.

Evidence files `local-check-v07.txt`, `browser-v07.txt`, `full-check-v07.txt`, `load-preview-v07.json`, `dependencies-v07.txt` and `men-download-v07.txt` document actual execution and blockers. Prior status follows for context.

# Skedio v0.6 — Reliable workflows & preview readiness

**Synthetic demonstration / engineering staging only. No real pupil data. Not a public launch or certified journal.** Incremental update of v0.5. No repository write access or public deployment.

## v0.6 implemented and verified
- Durable SQLite server-side synthetic form and attendance drafts, isolated by workspace and account. Separate table, no change to official records or school revision, 24-hour expiry (preview workspace expires after two hours), per-account and tenant quotas, rate limit, explicit deletion after submission, recovery when reopening the same form/context. The UI displays server save status, serializes writes, retries on reconnection, and blocks role switching if draft writes fail. It does not persist offline changes that never reached the server. No encrypted school-mode storage, cross-device conflict merge or file draft recovery. Draft endpoints disabled in authenticated-test and PostgreSQL modes. This feature is not intended for actual pupils.
- Assessment workflow: server-side pupil-overlap calculation across groups, per-school daily test limit, explicitly justified exception, day/holiday validation for tests and quizzes, versioned edit and cancel of future assessments, audit history. Preview of workload does not mutate school revision. Current implementation uses current group membership (not historical enrollment snapshots); counts Sprawdzian only, not all other assessment types. Family in-app notifications on creation, change and cancellation. Preference controls govern notification indicator by category, without deleting notification records. No push delivery.
- Inactive accounts removed from recipient selection, onboarding explains synthetic role workflow, responsive layout and modal controls improved. Browser DOM harness executed actual Chromium layout/clicks with test HTTP transport and synthetic data; 52 desktop and 51 mobile navigation paths, grade roundtrip, draft recovery and assessment create/edit/cancel passed. It is not native browser network/cookie/CSP/service-worker coverage.
- Local bounded preview load smoke: 6 isolated simultaneous workspaces, 108 HTTP requests, zero errors and no cross-tenant grade leakage. Not a national-scale capacity benchmark.
- Optional loopback-only TLS staging configuration (Nginx reverse proxy, secure cookies, rate/connection limits, app port private). External TLS files required; Docker/Nginx not executed here. Under a reverse proxy the application-level per-IP allocation limit remains shared by proxied visitors; do not remove it or trust arbitrary forwarded addresses without redesign.

## Evidence v0.6
- `evidence/local-check-v06.txt`: 67 discovered, 63 passed, 4 skipped (two native browser tests, PostgreSQL and CP-SAT). JavaScript syntax, synthetic witness validation and Node rendering also passed.
- `evidence/dom-browser-v06.txt`: Chromium DOM test passed independently.
- `evidence/browser-v06.txt`: both native Chromium navigation tests still blocked by administrator policy. This is not a pass.
- `evidence/full-check-v06.txt`: full release check remains blocked: ortools, psycopg, SKEDIO_TEST_POSTGRES.
- `evidence/load-preview-v06.json`: actual local concurrent smoke metrics.
- `evidence/benchmark-witness-v06.json`: 800 pupils/960 lesson constructed witness, not actual solver result.
- GitHub installed repository search still empty for otwarta-szkola; earlier writes returned 403. No remote CI, commit or hosted URL.

## Remaining gates
| Gate | Still mandatory |
|---|---|
| G1 Engineering | Native browser tests, PostgreSQL/RLS, actual CP-SAT benchmark, real IdP/MFA/passkeys, remote CI. |
| G2 Data and security | Normalized schema, restricted production roles, record/field authorization, audit, retention, encrypted backups and DPIA. |
| G3 Official documents | MEN XSD/XSLT mapping and actual validation; statutory grade sheets/certificates, archival/signatures. |
| G4 School workflows | Unequal A/B requirements, individualized groups and transfers, organization sheet, grade improvement/threshold policies, exceptional classification, complete school administration. |
| G5 Continuity | Approved-device encrypted persistent offline drafts and reconciliation; reliable external web push, file scanning/storage, arbitrary attachments, formal delivery. |
| G6 Public preview | Native browser acceptance, approved license, real HTTPS deployment, independent security review, realistic concurrency/load and abuse testing. |
| G7 Real pilot | Written agreement, operational owner, school acceptance, legal/privacy validation, independent audit, backup/PITR/restore/SLO. |
| G8 Public systems | Agreements and credentials for SIO/RSPO, national identity, mObywatel and Junior. |

## Prior version notes (historical context)
# Skedio v0.5 — UX, isolated preview and scheduling

**Synthetic demonstration / engineering staging only. Do not enter real pupil data or expose the raw Python HTTP server to the Internet.** Built incrementally from the delivered v0.4 ZIP. No repository write access or deployment was established.

## Implemented and locally verified
- Isolated synthetic preview: `python server.py --public-demo`. Separate database tenant and opaque HttpOnly workspace cookie per visitor, independent authentication session per selected role. Role switching stays inside the same workspace. Two-hour fixed lifetime, bounded workspace count, cleanup on allocation and periodically while server runs, explicit reset, password login disabled in preview. Rate and approximate size limits are prototype safeguards, not an externally validated DDoS defense. Public mode currently supports SQLite only.
- Weekly and alternating A/B plans: two independently validated sets of the existing weekly teaching requirements, school-year-anchored parity, date-aware projections, separate collision checks, explicit publication validation, historical plan preservation and week-specific locks. Each week must currently satisfy the same weekly hour requirements; unequal A/B teaching loads, configurable anchors and travel constraints remain unimplemented. Generator may return identical variants, particularly with fallback; manual edits can differentiate them. CP-SAT path not run here.
- Text-only message attachments: up to 3 UTF-8 TXT files of 64 KiB each, per-tenant quota, server validation, SHA-256 metadata, visibility only to message participants, authorized download. Atomic send/attachment storage. No arbitrary PDF/Office/media uploads, malware scanning, or external object store.
- UX: group roster based on actual teaching assignment rather than class label, group-scoped grade edits and bulk operations, family group visibility, current-week label, visible preview reset, accessible focus and mobile attendance improvements, manual and periodic refresh (30 seconds, pauses while a modal is open), temporary in-memory form and attendance drafts with recovery on reopening the same form. Drafts clear on role switching/logout, do not persist across reload, and attachments are not recovered. No offline official writes or automatic background submission. Browser interactions remain unverified.
- Benchmark: synthetic witness for 800 pupils, 32 classes, 36 teachers, 33 rooms and 960 weekly lessons; independent validator accepts the constructed witness. This is not a solver performance result. Actual CP-SAT benchmark and stricter full release check are wired into CI. Added browser scenario for isolation, draft recovery, attachments and reset, plus local regression tests.

## Evidence
- `evidence/local-check-v05.txt`: 62 tests discovered, 58 passed, 4 skipped (two browser tests, PostgreSQL, CP-SAT); JS syntax checks passed. Node VM rendered 20 role/fixture states, not a layout or interaction test.
- `evidence/browser-v05.txt`: separately attempted both browser cases; navigation to the test server failed at `ERR_BLOCKED_BY_ADMINISTRATOR`. No browser interaction result is claimed.
- `evidence/full-check-v05.txt`: full runner exits 2 because `ortools`, `psycopg`, `SKEDIO_TEST_POSTGRES` missing.
- `evidence/benchmark-witness-v05.json`: synthetic witness valid; `benchmark-solver-v05.json`: actual solver unavailable. Do not confuse witness construction with an optimization result.
- MEN package download still blocked by container DNS. No official report card, XSD-mapped export or legally valid archive claimed.

## Remaining mandatory gates (not completed)
| Gate | Required next implementation or verification |
|---|---|
| G1 Engineering | Run full CI on accessible repository; install real PostgreSQL and OR-Tools; verify RLS, CP-SAT benchmark, actual browser flows; real IdP/MFA/passkeys. Fix failures, not just configure tests. |
| G2 Data and security | Fully normalized relational schema + versioned migrations, separate restricted DB runtime and migration roles, comprehensive authorization and historical guardian access, production secrets and retention. Independent audit and DPIA. |
| G3 Official documentation | Obtain actual MEN XSD/XSLT, map each supported official document type and validate fixtures, statutory certificates and grade sheets, lawful signed archival and legal review. |
| G4 School workflows | Unequal A/B requirements, individualized groups and transfers, organizational sheet, exceptional classifications, appeals, special school types and hours/payroll, real migration formats. |
| G5 Communication and continuity | Push subscriptions and actual delivery/retry, arbitrary files only with proper scanning and storage, quiet hours; approved-device encrypted persistent drafts, offline conflict handling and explicit sync. Current temporary memory-only drafts do not satisfy that requirement. |
| G6 Public preview | Real HTTPS reverse proxy, resource limits, load/concurrency tests, browser/accessibility verification, signed builds, hosted preview link and approved open-source license. Current isolated local mode is not published. |
| G7 Real pilot | Written agreement and operational owner, school acceptance, legal/privacy validation, independently verified security, backup/PITR/restore/SLO. No real data before approval. |
| G8 Public systems | Agreements and credentials for SIO/RSPO, national identity, mObywatel and Junior. |

## Decisions and constraints
Existing Python/SQLite/vanilla JS architecture kept; no speculative rewrite. PostgreSQL adapter remains experimental; DB is not fully normalized. TXT attachment constraint intentional to avoid pretending arbitrary files are safe. EUPL-1.2 remains a recommendation pending rights-holder approval. Current GitHub connector repository search returns no installed matching repository; earlier writes returned 403. No commit, CI result, production hosting or official school deployment claimed.
