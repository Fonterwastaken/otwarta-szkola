# RC2 deployment entry point

For the zero-cost public synthetic preview follow [FREE_DEPLOYMENT.md](FREE_DEPLOYMENT.md) first. The VPS procedures below are historical/optional, not required for Render. The importer now creates `release/skedio-v1.0-rc2`.

# v0.9 release runbook — synthetic data only

1. Back up the existing synthetic database using `backup.py`; stop the old process and extract this release separately. Draft versions are migrated on startup; no downgrade writes.
2. Run `python release_check.py` locally. For full checks install `requirements-optional.txt`, provide disposable PostgreSQL according to the runbook below, install Playwright Chromium and run `python release_check.py --full`. Missing dependencies and skipped tests block full release. Do not waive these checks.
3. GitHub has an initial README commit only. On a machine with authenticated Git and configured user.name/user.email, run from this source directory:

```sh
python publish_repo.py --checkout ../otwarta-szkola-github --push
```

The target checkout must not exist. This imports a source-only allowlist to `release/skedio-v0.9`, without modifying main, and prints the review link after successful push. Review all changes and wait for actual green CI before merging. License requires rights-holder approval before declaring open source. No credentials, real data or local DB should enter the repository.
4. Review the TLS compose and CI smoke configuration with the operator; provision a controlled HTTPS staging host and certificate. Keep binary uploads disabled and the app inaccessible directly from the internet. Verify trust boundary, rate limits, secure cookies, HSTS, access scope, logs, backup and load against the actual host. The local proxy simulation is not this verification.
5. Obtain official MEN XSD/XSLT packages via authorized network access; implement and validate mapping, do not claim official compatibility based on internal exports.

Earlier instructions (historical; current v0.9 supersedes statements about repo access or version):

# v0.8 upgrade and verification

Use only synthetic data. Stop old app, back up demo DB using `backup.py`, extract v0.8 separately, run local checks, then start with the existing database path. New entity tables are created by startup; no downgrade writes. `python release_check.py --full` fails closed without required dependencies and disposable PostgreSQL DSN. Do not expose raw server.

Binary attachment gate is **off by default**. In isolated testing only, install and update ClamAV via a trusted operator, confirm `clamscan --version` and test clean/rejected/error cases; then set `SKEDIO_SCAN_BINARY=1` for the process. Do not enable on public hosting before review (synchronous bounded scan inside transaction, no quarantine/object store). Missing scanner means TXT only. Scanner is not installed or verified in this package's local environment.

GitHub: the repository remains inaccessible through the current integration. Once a rights-holder grants write access and approves licensing, upload this source tree to a review branch, run CI (including native Chromium + PostgreSQL + OR-Tools), and review failures before merging. Do not commit any SQLite DB, secrets, private backups, student data, or `.env`. See `OPEN_SOURCE.md`.

MEN: obtain both official bundles from https://www.gov.pl/web/edukacja/dzienniki-elektroniczne on a machine with authorized network access; verify the ZIP integrity with a trusted SHA-256, import with `men_bundle.py`, then implement and test the actual schema mapping. No claimed official XML yet.

Earlier instructions follow.

# v0.7 upgrade and verification

Back up the **synthetic** database before starting v0.7. Existing data remains compatible; startup creates tenant/position indexes and enables SQLite WAL. Stop the old process before upgrading. Do not copy only the main database file while a WAL database is running: use the backup utility or a consistent stopped snapshot.

The local HTTP server now bounds active worker threads to 32 and applies a 15-second socket idle timeout; this is staging hardening, not a replacement for a production application server, proxy or external security review. Keep it on loopback. `GET /api/revision` allows the UI to poll cheaply without a full reload when nothing changed. No SSE or approved-device offline storage yet.

```sh
SKEDIO_DOM_TEST=1 python release_check.py
python load_preview.py
python release_check.py --full
```

A failed full check is a release blocker. See `RELEASE_GATES.md` for explicit gate owners and criteria. No real school data or public hosting before the applicable gates are met. The prior instructions follow.

# Technical execution runbook (synthetic only)

## 1. Local upgrade
Stop the old application; make a private backup of the existing demo database. Extract v0.4 to a new directory. Use Python 3.11+ and Node.js. Do not copy real data into it.

```sh
python backup.py /path/to/old.sqlite /path/to/private-backup.sqlite
python release_check.py
python server.py --db /path/to/old.sqlite
```

Database upgrades are applied on startup; do not use an older version to write to the upgraded database. Old v0.2 in-memory sessions naturally disappear.

## 2. PostgreSQL / full CI
Install Docker Compose or provide a dedicated test PostgreSQL 16 instance. For Compose copy `.env.example` to `.env` and generate two independent random hexadecimal passwords (32+ characters), then:

```sh
docker compose up --build -d
docker compose exec app python server.py --set-password director
docker compose exec app python server.py --set-password teacher
```

Open http://127.0.0.1:8000. User IDs are synthetic (`director`, `teacher`, etc.), school `demo`. Compose intentionally enables password-only test mode and binds the port to loopback. Do not publish it. The DB role is not a superuser; database port is not published.

Full test runner requires a **separate disposable** PostgreSQL database and user (not superuser, no BYPASSRLS, CREATE in its test schema), dependency installation, a working browser, and Node:

```sh
python -m pip install -r requirements-optional.txt playwright
python -m playwright install chromium
# Set SKEDIO_TEST_POSTGRES to the dedicated test DSN in your environment.
python release_check.py --full
```

On Windows PowerShell use `$env:SKEDIO_TEST_POSTGRES='postgresql://...'`. The full runner exits nonzero when mandatory dependencies are missing. Never point it at a real school database. CI defines separate browser and PostgreSQL/CP-SAT jobs. Test results are required before merging/releasing. The local run is not an independent audit.

## 3. OIDC staging
Use a trusted operator-provisioned IdP, confidential client and HTTPS reverse proxy. Register exact callback `https://YOUR-STAGING-HOST/auth/callback`. Configure actual staff MFA policy and ACR values with the IdP; never infer assurance from unverified claims. Set these environment variables from the operator's secret store:

- `SKEDIO_OIDC_ISSUER`, `SKEDIO_OIDC_CLIENT_ID`, `SKEDIO_OIDC_CLIENT_SECRET`
- `SKEDIO_OIDC_REDIRECT_URI`, `SKEDIO_OIDC_AUTHORIZATION_ENDPOINT`, `SKEDIO_OIDC_TOKEN_ENDPOINT`, `SKEDIO_OIDC_JWKS_URI`
- `SKEDIO_OIDC_STAFF_ACR` (comma-separated accepted verified ACR values)

Prebind each verified synthetic identity explicitly; roles stay local. The subject is the stable `sub` for this OIDC client, not email.

```sh
python server.py --db /path/to/staging.sqlite --bind-oidc teacher https://YOUR-IDP SUBJECT
python server.py --db /path/to/staging.sqlite --oidc --secure-cookie
```

Proxy must enforce HTTPS and request limits, preserve the correct Host, and not log query strings from callbacks or session cookies. Login with an enrolled test account and verify MFA/role restrictions, invalid token rejection, logout and account disable. Local logout does not end the IdP's global SSO session. Passkeys, recovery, provisioning and MFA device management are the IdP's responsibility; they need operational validation. Use explicit tenant parameter on `/auth/start?tenant=...` for non-default synthetic schools.

## 4. Encrypted backup exercise
Requires cryptography. Protect the random key separately from the ciphertext; protect the source DB and temporary storage with OS permissions and disk encryption. This utility is for SQLite <=256 MiB only.

```sh
python ops.py keygen /private/backup.key
python ops.py backup /path/demo.sqlite /private/demo.enc --key /private/backup.key
python ops.py restore /private/demo.enc /private/restored.sqlite --key /private/backup.key
python server.py --db /private/restored.sqlite --port 8001
```

Restore to a new file, never overwrite a running database. Verify record counts, grades, lessons and role access; prior sessions must fail. PostgreSQL needs separately configured encrypted `pg_dump`/PITR, offsite backups and an actual restore exercise. Do not treat SQLite backup tests as PostgreSQL evidence.

## 5. MEN package
Official source: https://www.gov.pl/web/edukacja/dzienniki-elektroniczne . Download the current official package manually, verify provenance with the operator and calculate SHA-256 (PowerShell `Get-FileHash file.zip -Algorithm SHA256`).

```sh
python men_bundle.py file.zip men-schemas --sha256 REVIEWED_SHA256
python validate_xml.py candidate.xml men-schemas/path/to/schema.xsd
```

The installer preserves only supported XML formats, generates a manifest and marks mapping unverified. It does NOT generate an official journal. The actual field mapping, required school records and official test fixtures must be implemented after the official schema is available; legal/signature and archival rules must be verified. No official exports are enabled.

## 6. Publish and review
After repository write access is granted, copy package files into a working clone of `Fonterwastaken/otwarta-szkola`, excluding secrets/DB/backups. Commit on a feature branch (or initial main if genuinely empty), run CI and review changes. Do not merge a failing build. Do not publish a license without rights-holder approval. Use `STATUS.md` as the release checklist. A successful engineering suite is necessary but not sufficient for a real deployment; legal approval, operator and independent audit are still mandatory.

## 8. v0.4 synthetic walkthrough
Use a fresh SQLite database to obtain all five teacher accounts. Open the year workspace as each teacher and fill annual classification for the assigned groups. Director sets conduct grades and inspects readiness; enter explicit pupil-level decisions and type the year to close. Preview and confirm the next year; create classes and new assignments before generating the schedule. Student/parent can view their archived results. Never use these demonstrative reports as official school documents. Test future absences from the substitution screen, including multiple teachers, then publish proposals and check the same week in the student view.

## 9. v0.5 isolated preview (local only)
Use a new synthetic database. Do not mix it with school staging or real data.

```sh
python server.py --public-demo --db preview.sqlite3
# Or local container deployment (loopback only):
docker compose -f compose.preview.yaml up --build
```

Open http://127.0.0.1:8000. Two independent browser profiles receive different schools; switch roles within one profile to demonstrate the same school. Select “Zacznij od nowa” to delete only the current workspace. Workspaces expire 2 hours after allocation; periodic cleanup happens while server runs. Raw stdlib HTTP server is not hardened for public Internet. Before a public preview, use an approved HTTPS reverse proxy, `--secure-cookie`, resource quotas and externally tested access controls. Ensure proxy-level rate limits and do not trust arbitrary forwarded IP headers. Do not retain preview cookies or database contents in analytics/logs. Local Docker profile was prepared but not executed here.

Run `python benchmark.py` for the independently constructed synthetic schedule witness and `python benchmark.py --solve` for actual CP-SAT performance. The second exits nonzero when CP-SAT is absent or unable to find a valid solution. The full release check includes it. Full CI has not yet been executed remotely.


## v0.6 verification and restricted TLS staging

```sh
python release_check.py
SKEDIO_DOM_TEST=1 python release_check.py
python load_preview.py
python release_check.py --full
```

The DOM harness requires Playwright/Chromium. It exercises real DOM/layout via a test HTTP bridge, not native HTTP navigation. The full check requires real PostgreSQL and OR-Tools plus native browser checks. The local check allows optional skips and does not authorize production.

For **restricted, synthetic-only** TLS staging, prepare a valid certificate/key pair in an externally protected directory (`fullchain.pem`, `privkey.pem`), configure the hostname, and use:

```sh
export SKEDIO_TLS_DIR=/absolute/private/tls
 docker compose -f compose.preview.tls.yaml up --build -d
```

Only loopback port 8443 is bound, backend port is private. Verify TLS trust, cookie flags, origin checks, connection/request limiting, correct reverse proxy headers, and cleanup. This profile was not run in this environment. It is not a production hosting instruction; no public exposure before security review and load testing. The app-level IP allocation cap is currently shared behind the proxy; keep the limit and redesign trusted proxy identity before scaling. Never use real pupils' data in demo mode.

Drafts appear as saved only after server acknowledgement, are scoped to workspace/account, and are not official records. Test by reopening a saved form and switching roles; unsent changes during network outages remain in the current tab only. Authenticated-test mode intentionally does not store drafts server-side.


## v1.0-rc1: verified alternatives and one-time handoff

The new evidence supersedes older statements about lack of any HTTPS or actual large-solver tests. Run `python tls_smoke.py` on Linux with nginx/OpenSSL; this uses the actual Nginx config with temporary loopback ports and a locally trusted ephemeral certificate. It never binds externally. The public TLS Compose profile still needs deployment on an approved host and a real certificate.

With SciPy installed, `SKEDIO_SOLVER_ENGINE=milp python benchmark.py --solve --time-limit 45` executes independent mixed-integer optimization. In PowerShell use `$env:SKEDIO_SOLVER_ENGINE='milp'` then run the benchmark. This does not substitute for the CP-SAT integration gate. The solver's objective differs and its interactive time limit is shorter; failure to find a solution within the time budget must not be reported as infeasibility.

The draft export/import is explicit and synthetic only, available in Settings after logging in. It encrypts the draft bundle locally with a passphrase; no key is sent to the server. Import requires the same account/workspace and uses optimistic draft version checks, never automatically writes official records. If the demo expires, the old scope cannot be restored. Web Crypto requires HTTPS or localhost. This is not a general offline student-data deployment.

Run the local regression suite with `python release_check.py`; to additionally run the Chromium DOM harness use `SKEDIO_DOM_TEST=1 CHROMIUM_PATH=/usr/bin/chromium python -m unittest discover -s tests -p test_dom_browser.py -v` on Linux (set environment variables appropriately on Windows). Run `python release_check.py --full` on the actual integration host; it deliberately fails closed until all dependencies and native tests work. Do not disable those checks to produce a green badge.

Import the complete allowlisted source into a fresh Git clone using an authenticated machine:

```sh
python publish_repo.py --checkout ../otwarta-szkola-github-v10 --push
```

The branch is `release/skedio-v1.0-rc2`; open a pull request and wait for actual CI results before merge. No automatic release authorization, license grant or real-data deployment is performed. The package does not contain real pupil data or private keys.
