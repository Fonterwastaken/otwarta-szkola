# Skedio v0.3 — technical hardening

**Synthetic staging only. This release does not authorize processing real pupils' data.**

## Evidence from this build
- Local release suite: 42 discovered, 39 passed, 3 skipped (browser, real PostgreSQL, CP-SAT). All three JS files pass `node --check`; Python modules compile.
- Separate Chromium attempt on unmodified v0.2: local URL blocked by environment policy (`ERR_BLOCKED_BY_ADMINISTRATOR`). No visual/E2E pass claimed for v0.3.
- Full acceptance command exits 2 because `ortools`, `psycopg`, and `SKEDIO_TEST_POSTGRES` are missing. No live IdP or public-sector API was tested.
- Compose and CI YAML parsed, but Docker and PostgreSQL are not available in this runtime. CI is not executed remotely.

## Implemented and tested locally
- Persistent hashed session identifiers, expiry, auth-mode separation, logout and account-revocation; persistent fixed-window login throttling. Restore revokes sessions. No demo-session reuse in password or OIDC mode.
- OIDC adapter: authorization code, PKCE S256, state tied to browser cookie, nonce, one-use expiry, signed ID-token validation, issuer/audience/authorized-party checks, explicit subject mapping, staff ACR allowlist, no automatic provisioning or claim-derived roles. Local signed-token and replay tests. Requires HTTPS and trusted IdP configuration. MFA/passkeys are enforced/provided by the IdP, not implemented as native passkeys in Skedio.
- Schedule generation is a read operation; publication checks required counts and preserves lock references, manual move honors availability and locked lessons, substitution candidate checks include availability. No proof of nationwide scheduler performance.
- Classification updates require matching record version, including drafts. Added audit on publishing grades and freeze of more mutation paths after archive.
- Family message projection hides other recipients' identities and read status for incoming group announcements. This is not a comprehensive privacy audit.
- Encrypted SQLite backup/restore (AES-256-GCM; key kept separately), integrity check, refusal to overwrite target, tamper rejection, session revocation on restore. Offline operator CLI; not PostgreSQL backup or live disk encryption.
- `/api/ready` database connectivity probe. Docker Compose for loopback-only synthetic PostgreSQL staging; non-superuser database role. JS shell cache version incremented.
- Safe local installer for reviewed MEN schema ZIP with explicit SHA-256, path traversal checks, bounded size and file manifest. No official XML output added: mapping remains missing.

## Implemented but unverified against required external environment
- PostgreSQL row-level policies (ENABLE + FORCE RLS) for tenants and entity tables, transaction-local tenant scope; refuse superuser/BYPASSRLS application role. CI test queries outside the active tenant and without scope. App role owns schema and sets tenant scope: defense in depth, not a boundary against arbitrary SQL execution or compromised app credentials. Session/flow tables are intentionally separately accessed by hashed IDs; restricted database access remains necessary. The storage model remains record JSON split into per-entity tables; full normalization and a separate migration/least-privilege runtime role are outstanding.
- CP-SAT adapter preserved; CI prepared with actual dependencies. Browser checks prepared. OIDC configuration and end-to-end IdP exchange require real integration tests.

## Open gates — do not mark as complete
| Priority | Remaining item | Required acceptance evidence |
|---|---|---|
| P0 | Real PostgreSQL + RLS, solver, browser | GitHub CI green with actual dependencies, no skipped required tests; direct cross-tenant read/write denial, performance and browser flows |
| P0 | Normalized relational model and migrations | Versioned schema upgrades, constraints/FKs and production-size migration rehearsal; separate runtime DB role |
| P0 | Live OIDC/MFA/passkeys | Operator-controlled IdP with actual ACR mapping, session/role revocation, recovery and browser tests |
| P0 | Official MEN XML | Trusted current XSD/XSLT package, full mapping of required fields and journal types, golden fixtures, signature/archive requirements reviewed; no internal XML labeled official |
| P1 | Year lifecycle | Full annual classification, conduct grades, report cards, promotion, graduation, historical access, next-year creation |
| P1 | Schedule | A/B, holidays and exceptions, multi-building travel, date-aware substitution optimization and payroll exports |
| P1 | Communications | Push, attachments with malware screening, delivery retry, privacy and quiet hours |
| P1 | Offline | Approved device controls and encrypted persistent drafts, safe conflict resolution; current shell cache is NOT an offline journal |
| P1 | Operational continuity | PostgreSQL backup/restore and PITR exercise, encrypted storage, key management, monitoring/SLO, failover, retention and deletion policies |
| P1 | Privacy / legal | Complete record/field permissions, guardianship and adulthood rules, DPIA, independent security and accessibility audit, legal validation, school/operator agreements |
| P2 | Government integration | Approved credentials/contracts for SIO, RSPO, mObywatel, Junior, Węzeł Krajowy; no fake implementation |

## GitHub
Earlier attempts to write `Fonterwastaken/otwarta-szkola` returned 403. This package is local and has not been pushed. Repository access must be granted before CI can run there.

## Decisions
Preserved Python/SQLite/vanilla JS and the v0.2 model rather than rewriting the application. PostgreSQL, CP-SAT and OIDC are optional staging capabilities. No mandatory external dependencies for basic demo. No real student data or secrets included. EUPL-1.2 remains a recommendation pending rights-holder decision.
