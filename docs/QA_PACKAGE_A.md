# Package A — engineering acceptance and handover

Synthetic preview only. This is a closure checklist, not evidence of approval for real pupil data.

## Verified reference

The successful V2 CI run [49039144443](https://github.com/Fonterwastaken/otwarta-szkola/actions/runs/49039144443) tested exact commit `e27bacefee47838ad9826713367ca11f64bcd3ee`:
- 130 tests, no skipped tests; full-engineering, preview-tls and free-host green.
- 800 pupils, 32 classes, 36 teachers, 33 rooms and 960 weekly lessons; witness validation and CP-SAT feasible with zero solver errors (120.416 s solver).
- 24 isolated synthetic workspaces, 264 requests, zero errors; median 192.5 ms, p95 640 ms, max 793.4 ms in the CI proxy simulation, not public-host latency.
- Visual artifact 16644124252: 147 PNGs, including 19 dark/large-text captures and 2 dense-plan captures. Retrieved ZIP SHA-256 `212687008607cd8559a9d00cfa5f7cee6b60f62a5cde290d3e7910e44215151f`. Review via contact sheets plus selected actual-size views found narrow roster clipping, wrapped averages, avatar initials and mobile navigation labels. **Reviewed reference, not a fully approved release baseline.**
- Previous artifact 16643379646, run 49037369140, 134 PNGs, ZIP SHA-256 `b21d35d60e498572481b5b5d282dcf3c7b8a84c5bacaff19e59e6bc2bd4461bf`. Actual comparison: 13 added, 0 missing, 44 changed dimensions, 89 changed pixels at equal dimensions, 1 identical. Expected date/layout changes also affect pixels. Do not equate visual difference with a defect.

## Package A implementation and acceptance gates

| Item | Implementation / evidence | Exit condition |
|---|---|---|
| A01 CI | Original full-engineering, TLS and bounded free-host jobs kept. New Chromium, Firefox, WebKit jobs with no silent skip. | All six jobs green on exact final SHA. |
| A02 Visual QA | Addressed mobile roster clipping, long nav labels, split decimal averages and avatar initials; new engine-specific screenshots and large/dark reflow assertions. | Review candidate artifacts at actual size; no inaccessible controls or clipped important information. |
| A03 Regression | `scripts/compare_visuals.py`, reviewed prior reference, manual `visual-compare.yml` workflow accepts exact successful run IDs. | Human reviewer records approved candidate SHA and artifact, changed/missing/added/resized findings resolved. |
| A04 Reflow | Eight widths, all main role routes and teacher tabs, 320 CSS px empty states, narrow dark/large text and touch target checks. | All cross-engine tests pass. CSS widths approximate reflow at zoom; not evidence of actual 200% browser zoom. |
| A05 Accessibility | Skip target, accessible select/grade names, keyboard open/close/focus tests, reduced motion and axe-core WCAG findings. Critical semantic rules gated; complete report retained. | Resolve remaining applicable axe findings; keyboard-only and actual assistive technology acceptance. |
| A06 Devices | Desktop browser engines incl. WebKit, narrow viewport and touch-sized controls. | Physical iPhone Safari + Android Chrome; native keyboard, screen reader and safe-area checks. Not interchangeable with emulation. |
| A07 Performance | Linear inbox thread index, student/column grade indexes, keyed roster/grade sections. CI synthetic UI projections: 960 lessons, 800 pupils, 30×20 grade cells, 1000 threads; 5 timed renders each with coarse 3 s maximum CI gate. | Exact candidate report confirms counts, filtering and timing. Physical mobile timing and real teacher workload remain separate. |
| A08 Edge cases | Actual browser empty-state render, existing concurrency, privacy, authorization, draft recovery, offline indication and isolation tests. | Exact candidate suite passes; fix real defects rather than changing test thresholds. |
| A09 Deployment | Free profile, managed-origin and TLS checks, exact immutable SHA endpoint, bounded memory/CPU, read-only readiness probe, CI rollback rehearsal to prior green commit. | Operator approves rights/license and free service; verify actual assigned HTTPS URL, deployed SHA, dashboard health/alerts and actual rollback plan. No paid resources. |

## Reproduce

From repository root, install Playwright + tzdata and its native browser binaries. The existing `python release_check.py --full` still requires disposable PostgreSQL, optional dependencies, Node, Nginx and OpenSSL.

```sh
python -m pip install playwright tzdata
python -m playwright install --with-deps chromium firefox webkit
npm install --prefix .qa-tools --no-save --ignore-scripts axe-core@4.10.3
python scripts/qa_package_a.py --engine chromium --axe .qa-tools/node_modules/axe-core/axe.min.js --output qa-chromium
python scripts/qa_package_a.py --engine firefox --axe .qa-tools/node_modules/axe-core/axe.min.js --output qa-firefox
python scripts/qa_package_a.py --engine webkit --axe .qa-tools/node_modules/axe-core/axe.min.js --output qa-webkit
```

All QA fixtures are synthetic and local. The performance runner deliberately uses browser projection only; it does not persist invented students, collisions or grades. Real browser engines are used, not real phones. Inspect `report.json` and PNGs in each QA artifact. Automated axe is not an accessibility certificate. Do not commit .qa-tools, generated reports with secrets or real data.

Visual compare after workflow is present on default branch: run Compare visual artifacts manually with the approved baseline CI run ID and candidate CI run ID. It verifies successful source runs and reports pixel differences. Alternatively download both ZIPs and run `python scripts/compare_visuals.py baseline.zip candidate.zip --output review.json`. Preserve the exact artifact/SHA and manually accept differences; artifact retention is finite.

## Manual acceptance — one consolidated session

Record date, exact candidate SHA, platform/browser version, screen reader version if applicable, pass/fail, evidence and issue per item. Use only a disposable synthetic workspace.

| Device / task | Expected result |
|---|---|
| iPhone Safari, portrait and landscape | No horizontal page scroll; safe-area nav and dialogs; native keyboard does not hide save; calendar/selector popup remains reachable; back retains state. |
| Android Chrome, portrait and landscape | Same checks; system back and keyboard; touch targets, grade entry and reconnect. |
| Desktop at actual 200% browser zoom | Reflow at 1280×720 and 1440×900 before zoom, no obscured save or essential status, no horizontal page scroll outside intended tables. |
| Keyboard-only teacher | Tab/Shift+Tab, skip, Ctrl/Cmd+K, select and Escape, grade entry, attendance exception focus, save/close; visible focus and no trap outside modal. |
| VoiceOver, TalkBack, NVDA | Role/child selection; grade value/title/weight/draft, calendar date, form errors, selected option, attendance status and save announcement; correct reading order. |
| Actual managed HTTPS host | Assigned domain, expected immutable SHA, no real data, secure cookie/HSTS, isolation and reset, bounded resources, dashboard errors/health and confirmed recovery procedure. |

Human approval: reviewer(s) ______; exact SHA ______; artifacts ______; unresolved blockers ______; decision ______. Do not fill these on behalf of an absent reviewer.

## Deployment verification / rollback

Only after all applicable preview gates and review. Use the actual assigned HTTPS host, not a guessed name. See FREE_DEPLOYMENT.md. After deployment:

```sh
python deploy/free_smoke.py https://YOUR-ASSIGNED-HOST.onrender.com --expected-sha APPROVED_40_CHAR_SHA --probe-only
python deploy/free_smoke.py https://YOUR-ASSIGNED-HOST.onrender.com --expected-sha APPROVED_40_CHAR_SHA
```

The first probe is read-only and creates no workspace. The second runs a disposable synthetic workflow and resets both isolated workspaces. Use deployment events or manual checks, not keepalive automation to evade the free tier. CI rehearses local rollback by rebuilding the prior verified SHA and smoke-testing it under the same resource limits. Actual managed-host rollback and alerts require operator access. No real data may enter the free service. Package B human user tasks and all real-school gates remain separate.
