# Skedio 2.0 — implementation comparison
Source of truth: SKEDIO_V2_SPEC.md. Status is code presence, not release acceptance.
PR #6 and PR #7: merged; all three CI jobs passed on push and pull request. PR #8: implementation on redesign/v2-polish pending full CI/merge. Render not independently verified.
| Requirement | Implemented through PR #8 | Remaining before full acceptance |
|---|---|---|
| F01 | Stable shell, canonical insets, lean dashboards, shared controls, calendar and inbox | Remaining legacy CSS cleanup and incremental rendering of arbitrary main content, manual screenshot review |
| F02 | App-rendered searchable select, multi-select, date/time, quick dates, bounds, workload preview, focus and outside/Escape | Short-choice segmented controls, complete screen-reader/collision/device testing |
| T01 | Current/next lesson and actual-day agenda, attention, 30-second refresh | Local clock/timezone and real-user acceptance |
| T02 | In-shell lesson workspace with persistent contextual tabs and history restore, draft attendance, curriculum suggestion, separate saves, exception filter | Browser regression verification, direct shared URLs and further focus/polish; material read opens secondary dialog |
| T03 | Shared class context, pinned classes in preferences, per-session remembered tab/filter, attendance term/all, materials/tasks and profile | Persist contexts across devices, remove duplicate primary navigation after validating discoverability |
| T04 | Persisted empty columns, four scales, assessment link, inline entry, paste, drafts/version checks, metadata, scoped publish, sorting/filter, sequential mode and conservative homogeneous legacy migration | Published correction and metadata edge cases, benchmark on real teachers, mixed legacy columns stay read-only as series |
| C01 | Week grid/day list, date jump, lessons/exams/tasks/holidays, proportional minimum row heights, live line, sticky day headers | Exact time-axis geometry for overlapping classes, event model beyond existing records, conflict visualization and full direct editor |
| S01 | Lean home, current/next and remaining lessons, exact grade, task/reminder and unread changes feed | Complete since-last-visit tracking and actual device/holiday testing |
| S02 | Direct attendance entry, chronological grades, exact details with retake links, semester summary, excuse status and whole-day selection | Historical filters and complete classification/retake policy presentation |
| S03 | Durable assigned tasks, original roster snapshot on edits, personal preparation, 14-day/month/list views, due reminders on home | Scheduled push reminders, optional submission/feedback; no background delivery claimed |
| M01 | Split inbox, mobile back, thread IDs/read state, search all visible messages in thread, multi-recipient/group picker (20 max), optional reply subject, attachments | Group counts above limit, further mobile thread usability, recipient testing |
| M02 | Context ranking, exact notification target, substitution date/lesson deep link, safe stale fallback | Older notifications without targets, exact link for generic whole-school schedule publications |
| O01 | Substitution queues, available-candidate read model, staged plan UI and explicit confirmation, admission plus optional existing guardian, document state filters, year readiness progress, settings separation, broader audit labels | Full conflict visualization and new guardian account onboarding, full audit mapping, verified operational acceptance |
| Q01 | Existing tests, expanded domain/browser coverage, screenshots per role/route at desktop/mobile, width stress and large/dark home snapshots | Latest full CI, inspect actual screenshots, approved baselines, long/empty stress on all pages, physical iOS/Android, screen readers and human timed flows |
No claim that all requirements or visual bugs are completed. Do not merge failing CI or use real student data without existing release gates.
