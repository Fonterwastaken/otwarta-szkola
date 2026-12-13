# Skedio V2 — final release candidate acceptance contract

This is the single closure backlog for V2. Do not start a new cosmetic iteration unless an acceptance criterion fails. Implementation is not equivalent to verified acceptance. Work on synthetic data only until all applicable gates in RELEASE_GATES.md are signed off.

## Evidence and scope
- Reference green run: 49037369140, commit f94c98dd55c023feb689103f71bbb21f58d0a5c5. All three CI jobs passed; 126 tests, zero skips; 134 screenshots. Large-school engineering fixture: 800 pupils, 32 classes, 36 teachers, 33 rooms, 960 weekly lessons; zero witness validation errors. It is not a real school pilot or a 960-lesson UI benchmark.
- Final candidate extends this reference: private overview acknowledgement per authorized child, direct day excuses, full subject attendance history, retake explanation, resumable grade drafts, keyed rows, scoped group selection and explicit send limit, reply draft continuity, plan-week notification, Warsaw school clock, coherent headers/queues, keyboard focus in attendance, and narrow dark/large-text regression checks.
- V2 reference run 49039144443 subsequently passed 130 tests and all three existing jobs, with 147 PNGs. Package A extends this exact reference with three additional native browser jobs, automated accessibility reports, full-size synthetic UI stress, reviewed visual comparisons and versioned host/rollback checks. See [QA_PACKAGE_A.md](QA_PACKAGE_A.md) for precise evidence and remaining manual acceptance. Never copy a failed build into a release baseline.

## Verified release reference (2026-12-13)
- Exact SHA `88fb96f42efbb2269f19c092218bd68a6d25c34b`, [run 49109924906](https://github.com/Fonterwastaken/otwarta-szkola/actions/runs/49109924906): all six CI jobs passed; 136 tests, zero skips; 45 desktop and 45 mobile DOM routes.
- Visual artifact 16674443361: 135 PNGs with a matching manifest of role, route, tab, heading, theme and viewport. Contact-sheet review across six roles completed; representative screenshots inspected. Full physical device, assistive technology and timed staff acceptance are still open.
- This is evidence for the reference SHA only. Re-run all gates after any subsequent change. An authorized rights-holder must still approve licensing; LICENSE is absent at the reference. Confirm a private vulnerability channel, incident owner, deployment URL, version-matched smoke and rollback before public sharing.

## A — Engineering and product acceptance (P0 for public synthetic preview)

| ID | Scenario | Acceptance evidence / exit condition |
|---|---|---|
| A01 | Continuous integration | All preview-tls, free-host, full-engineering and ux-acceptance (Chromium, Firefox, WebKit) green on exact final SHA, no skipped tests or weakened assertions. |
| A02 | Core navigation | Every role and all class workspace tabs at 320/360/390/430/768/1024/1440/1920; no viewport overflow, unreachable actions, shifting shell, stale filter or unexpected remount. |
| A03 | Visual baseline | Review candidate screenshots at actual size, including dense/empty/long labels and dark/large text. Approve an exact SHA and artifact; compare_visuals.py flags differences, not approval. |
| A04 | Forms and keyboard | Custom selectors/calendar/search, visible focus, Escape/outside, accessible names and error recovery; no lost draft, file-loss warning, no duplicate writes on retry. |
| A05 | Teacher daily work | Current/next lesson and actual date/time across weekends, holidays, local midnight and DST; opening lesson in one action; topic and attendance suggestions explicitly confirmed; individual and batch saves preserve history and permissions. |
| A06 | Class work | One assignment context across journal/grades/attendance/assessment/materials/roster; restore last context on another session, stale authorization denied. No duplicated primary routes. |
| A07 | Gradebook | Four scales, empty columns, exact cell focus, paste, 30 entries and phone sequence, local draft resume, scoped publication and stale versions; audited correction, retake policy and metadata; classification remains separate. |
| A08 | Calendar | Compare week/day, filters by class/teacher/room, changed/cancelled lessons, holidays, actual durations, direct links; validate collisions before write and again atomically; test dense synthetic 32-class scenario plus real scheduling witness. |
| A09 | Student | Latest grade reachable in 0–1 actions, read detail and linked retake, correct term/attendance denominator, complete attendance history, planner and school-assigned tasks, latest changes independent of per-child review marker. |
| A10 | Parent | Select child consistently; verify no cross-child state leak, whole-day excuse opens with correct eligible lessons, duplicate and unauthorized requests blocked; decisions and history visible. |
| A11 | Communications | Compose groups including >20 via separately confirmed batches, no auto-send, authorized recipients only, recipient count, same-thread reply and attachments/draft preservation; safe stale notification links and dated plan week. |
| A12 | Operations | Admission and existing guardian link, reassignments/withdrawal, substitution coverage, request queue, document states, year readiness, archive and audit; active/inactive filters correct after refresh. |
| A13 | Real client accessibility | Physical iOS Safari and Android Chrome, desktop keyboard-only, VoiceOver/TalkBack/NVDA, 200% zoom, reduced motion and focus order. Automated Chromium is necessary but not sufficient. |
| A14 | Human task time | 3 teachers, 3 students/parents, 1 secretary, 1 director complete synthetic tasks unaided; record errors and times. Targets: current lesson 0 clicks, open 1, change attendance 1, 30 grades <60s after metadata, assessment 3–4 actions plus title, whole-day excuse 3–4 actions. Fix blockers, not individual aesthetic preferences. |

## B — Public synthetic preview and real pilot are separate
- Preview: rights/license review, public HTTPS deployment, isolated and resettable tenants, resource limits, monitoring, mobile device and accessibility smoke, clear synthetic-only label; verify exact deployed version and rollback. No real student data.
- Real pilot: complete G2–G7. Named legal operator, agreement and DPIA, independent security audit, school acceptance, normalized storage/access review, actual IdP/MFA, real load test, encrypted PostgreSQL backup/PITR restore, incident procedures/SLO, and current MEN document schemas and official document/signature/retention validation. Secure guardian/student account provisioning via approved identity process, not ad hoc passwords or automatic grants. Time-bound guardian history and enrollment exceptions must be verified.
- Connectivity: encrypted offline storage with conflict resolution and consented monitored push; attachment quarantine and real scanner before enabling real binary uploads. In-app notifications and demo draft sync do not constitute production push or offline support.
- External systems (SIO/RSPO, national identity, mObywatel/Junior) require separate authorized agreements and interoperability evidence; not assumed mandatory to demonstrate V2, never pretend integration exists.

## C — Explicitly deferred until pilot evidence
New calendar event types beyond current school events/tasks/assessments, submissions/feedback workflow, automatic mass messaging, speculative dashboard widgets, comprehensive cosmetic rewrite and integrations without an approved customer requirement. Mixed historical grade series remain read-only until a safe migration policy exists. Finish genuine blockers in A/B; do not loop through arbitrary redesigns.

## Release decision
A01–A14 and applicable preview infrastructure must pass for a polished public synthetic preview; B's real-pilot controls must pass before any real pupil data. Remaining work is split into engineering remediation, staff/device acceptance and operator/security/legal work. No claim of production readiness from a green build alone.

## A–H final workflow pass
The candidate prioritizes imminent unstaffed substitutions and oldest actionable requests, provides direct continuation of unfinished grade columns, explicit calendar change labels and per-change attendance undo, and aligns the 900px mobile grade mode with the mobile layout. The entry page offers a real teacher session and concrete role tasks. Student profile offers a preselected document action. Draft recovery has an explicit retry. The optional demo-only UX measurement is tab-local and records allowlisted command aggregates, not content, identifiers, full task time or background analytics; export is manual. No personal data collection is added. Re-run all six CI jobs on the exact candidate, inspect visual artifacts and conduct the A13/A14 physical-device and human tasks. No external acceptance or release authorization is implied.

## Final P0 continuation
Numeric shortcuts 1–6 work in the explicit sequential grade picker without changing free-form input. The conversation distinguishes sent and incoming messages, preserves the original thread heading and shows draft status. Native invalid fields expose linked inline error text; backend failures retain the form-level error. Task diagnostics are opt-in, in-memory and aggregate-only: explicit start, completion on the confirmed command, abandonment on tracked exit, and active-task state. They are not exhaustive funnel analytics or a human benchmark. Manual test protocol and exact-SHA device acceptance remain mandatory.

## Moderated acceptance protocol — one session per role
Use fictional demo data only, exact candidate SHA and a clean browser context per participant. Do not instruct the participant where to click; give the goal, then record success, time, actions, errors and whether help was required. Stop if private data appears. Use the optional tab-only measurement and export only aggregates after informed opt-in. The observer separately records the full task time (including reading/decision time); automated command latency is not a human task time.

| Scenario | Starting screen | Goal and completion evidence | Target |
|---|---|---|---|
| Teacher — lesson | Home, during an actual scheduled demo lesson | Open lesson and see correct class/subject/room | 1 action |
| Teacher — attendance | Editable lesson | Mark one student absent, undo, verify remaining state, save | 1 action to change |
| Teacher — grading | Column parameters already saved | Enter 30 fictional results in sequence, review, save drafts, confirm publication separately | <60 s to enter and save drafts |
| Student — result | Home | Open latest published grade and its context | <=1 action |
| Parent — absence | Home with eligible day | Select day, supply reason, confirm, verify status | 3–4 actions plus typing |
| Director — substitute | Home with unstaffed draft | Review correct day/lesson, choose eligible candidate, confirm publication | No duplicated data entry |
| Secretary — admission | Home | Create synthetic pupil, choose class, verify profile; prepare a document from profile | One continuous workflow |
| Recovery | Unsaved form, synthetic data | Lose connection, preserve input, retry, refresh after acknowledged save | No acknowledged data loss |

Record device/browser, candidate SHA, task ID, pass/fail, seconds, count, help needed, observation and severity; no participant names or student data. Repeat on physical iOS Safari and Android Chrome, including keyboard open, 200% zoom where supported, screen reader and network interruption. Fix any lost work, impossible task, wrong recipient/child/lesson, accidental publication or inaccessible primary action before launch. The checklist is a protocol, not a signed-off result.
