# Skedio v1.0 RC2 — Free Public Preview

**Not an authorized production school journal. No real student data.**

- Added `Dockerfile.free`, `render.yaml`, `start_free.py` and `deploy/free_smoke.py` for one managed Free web service; no disk/database/add-on is provisioned. The service uses a fresh temporary SQLite database on every start and discards all demo workspaces at restart.
- The public launcher accepts the assigned `onrender.com` hostname and `PORT`, ignores any external database configuration, enables Secure/HttpOnly/SameSite cookies, checks exact HTTPS Origin on POST, and does not trust unpinned forwarded IP headers. TLS terminates at the Render edge, not the application port.
- 16 workspaces, 8 active workers, one concurrent solve and limits of 80 assignments / 240 lessons per cycle for the free instance; per-peer allocation and per-workspace command/solve limits; the edge may share the peer address, so allocation limits can be shared by multiple visitors. These are conservative configured limits, not verified hosting throughput.
- Local RC2 regression: 108 tests defined; 102 passed in default run (6 skipped), two separate Chromium DOM tests passed (103 routes). Four native/optional integration cases remain open. Local launcher HTTP smoke passed including genuine MILP generation. See `evidence/*v10rc2.txt`.
- New CI job builds the Free Docker image, runs it with a 512 MiB memory limit and exercises the same smoke. Docker is not installed here; remote CI has not yet run. Render Blueprint and actual hosting/HTTPS require deployment and post-deploy smoke. Raw git access remains DNS-blocked; full source not published by this session.
- All external legal/security/operator gates from RC1 remain in force. License has not been granted by this package; do not treat public source as a licensed open-source distribution without rights-holder agreement.

## Prior RC1 evidence (historical)

- 104 defined test cases: 98 passed in local suite, plus the two Chromium DOM tests passed separately; 100 distinct passed, four outstanding (two native browser cases, PostgreSQL, CP-SAT). Native browser attempts actually failed with `ERR_BLOCKED_BY_ADMINISTRATOR`. Full release check exits 2 because OR-Tools, psycopg and PostgreSQL DSN are absent.
- Independent SciPy/HiGHS MILP solver generated a complete synthetic timetable for 800 students / 32 groups / 960 lessons in 15.593 s with zero validation errors. It enforces hard conflicts, requirements, teacher availability, room capacity/type and fixed rooms; its objective penalizes late lessons and repeated subjects, not the full CP-SAT gap objective. The 45 s benchmark is distinct from interactive time limits. Small installations retain the bounded backtracking solver if neither dependency is installed. No claim of optimality or CP-SAT verification.
- Actual Nginx loopback HTTPS smoke: certificate verification, HSTS, HttpOnly/Secure/SameSite cookies, authenticated state, same-origin rejection, logout/session revocation. Not an external host or trusted public certificate.
- Password-encrypted manual synthetic draft backup via Web Crypto (AES-256-GCM, PBKDF2-SHA256 600k iterations); scope isolation, tamper/wrong-password rejection, restore into versioned server drafts (not official records). Cryptographic roundtrip verified in Node; native browser integration still open. No automatic offline data cache or real-data approved-device policy.
- Validated quiet hours, in-app signaling and durable existing outbox. Not background Web Push. On 401 during refresh, discard stale view and require login.
- Complete synthetic school-year HTTP workflow and existing regression coverage retained. Chromium DOM: 52 desktop, 51 mobile routes. DOM harness uses HTTP bridge, not browser-native networking.
- Updated source importer to branch `release/skedio-v1.0-rc1`; full source still not on GitHub (raw container DNS is unavailable). Existing remote README commit is not a source deployment.

## External / remaining gates
Actual PostgreSQL, CP-SAT, native browser CI, OIDC/ClamAV; full relational normalization and granular writes; real-data offline policy and background Web Push; official MEN mapping (no authorized schema fixture available in the runtime); independent security audit, school/operator agreements and DPIA; rights-holder license approval; actual remote source publication, CI and HTTPS staging. See RELEASE_GATES.md. Do not copy real data into this application.
