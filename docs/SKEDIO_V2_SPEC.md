# Skedio 2.0 — product specification and acceptance ledger
Canonical specification following the December 12, 2026 product audit. No item is accepted merely because its code exists. Statuses: implemented / partial / missing / verified (test evidence). Update this ledger after every patch; never drop requirements silently.

## Product principles
Teaching OS: conduct lessons, not forms. School Life OS: know what is happening and what to do next. School Operations: resolve work queues, not navigate technical modules. One object/context across all entry points. Suggest known information, never silently confirm official attendance, grades or records. No extra features until these flows are coherent. Preserve permissions, transaction boundaries, history, drafts and explicit publication. Synthetic demo only pending release gates.

## F01 — shell and visual system (P0)
Neutral Attio/Linear-inspired canvas; 242px sidebar, 60px topbar, 28px desktop and 16px mobile content insets (narrow 12px), 26–28/24px headings, 15–16/16px body, 38–40/44–48px controls, 46–50/56–64px rows, 24/20px section rhythm, 6–10/8–12px radii. One canonical token set and layout, no page-specific horizontal drift, stable scrollbar gutter, persistent shell and focused inputs, no needless cards, duplicate actions or decorative color. Responsive hierarchy, no page-level horizontal overflow, stable loading/empty/error states, dark and large-text modes. Separate demo controls from everyday use.

## F02 — components (P0)
Unified accessible select/combobox with searchable long lists and checked selection; short choices as segments; multi-select for authorized people; custom calendar with month navigation, keyboard, quick dates, valid bounds, school days and visible exam workload before choosing. One menu/popover behavior (outside/Escape, focus restoration, no nesting, viewport collision handling); drawers for quick details, full workspaces for long tasks, confirmation for consequential actions. Native semantic controls retained as necessary for form validity; no OS-styled menus in primary work. Stable labels, inline validation, explicit save/publish, recoverable drafts, attachment loss warning, busy state, offline status.

## T01 — teacher Today (P0)
Current/next lesson with time, class, room and one action; stable daily agenda with saved/missing/cancelled/changed status; attention queue (missing started lessons, pending requests, unread messages), no generic metric cards or duplicate navigation. Live clock independent of server revision. Weekend and holiday next-school-day fallback, no guess about bell duration.

## T02 — lesson workspace (P0)
One full workspace, context from dashboard/plan/search. Topic suggestion from next unfinished curriculum unit; allow edits, preserve existing record and draft. Previous same-day attendance suggestion limited to authorized roster, no inferred late/excused/exempt. Explicit confirmation, exceptions highlighted without moving focused rows, clear/restore/undo, all statuses readable. Sticky save; separate grade, material and assessment operations with shared context, independent failure and drafts. No automatic official entries. All-class batches scoped to class and subject; future lessons not labelled overdue.

## T03 — class workspace (P0)
One class/subject selection, favorites, remember tab/filter/scroll, shared journal, grades, attendance matrix, assessments, materials and roster. No redundant primary navigation (compatibility deep links allowed). Click student retains selected assignment. History per pupil and date, roster/profile within permissions.

## T04 — gradebook (P0)
Persistent column entity, including empty columns, stable ID independent of title, optional assessment link, category/scale/weight/date. Inline editable draft cells in matrix, sticky student names/header, sorting/filter, keyboard/paste validation and phone sequence. Numeric, point, symbol and descriptive scales. Add missing result to existing column, column metadata editing, scoped publish, explicit draft versus publication, published corrections versioned with audit; retakes retain original. Never silently publish. Atomic batches, authorized roster only. Existing grades preserved through migration.

## C01 — calendar (P0)
Custom week desktop grid with actual times, fixed day headers, now line, subtle subject colors, marked changes/cancellations. Mobile day list, swipe and week strip, date jumping. Shared school events, assessment and lesson filters; holiday-aware. Detail opens correct context. Director editing separate from read view: validate conflicts before publishing, no unsafe drag changes. ICS secondary. Bell duration configured not guessed.

## S01 — student Today (P0)
Current or next lesson, room and next stop; compact recent changes, new grade, upcoming obligation; remaining day; after school emphasize tomorrow/tasks. No generic stats. Real-time transitions without destroying focus. Parent selects child consistently.

## S02 — student results/attendance (P0)
Subjects and chronological recent grades, semester filter, click exact grade including weight/comment/retake, classification distinct from mathematical average. Simulators secondary. Attendance direct entry, semester summary, recent absences and excuse status, simple subject breakdown, detailed history on demand. Parent bulk excuse by day, one reason, no duplicate requests.

## S03 — planner (P0)
Combined deadlines, assessments, personal tasks and missed topics; school-assigned tasks as distinct durable objects, preparation completion separate from official deadlines, calendar/list, reminders. Never claim personal tasks equal assigned homework.

## M01 — communication (P1)
Two-pane inbox desktop, mobile detail with back, real thread IDs (no title-based grouping), unread/all/sent/announcements, search recipient once, authorized group/multiple recipients, inline reply, optional subject in reply, attachments and safe drafts. No unsolicited messages.

## M02 — search and notifications (P1)
Single palette, keyboard/outside/Escape, tolerant Polish search, context ranking, recent results scoped to actor, direct object navigation. Notification target IDs for grade/message/request/document/assessment/plan with safe fallback for stale/deleted items and reauthorization on open.

## O01 — school operations (P1)
Substitution queue with missing coverage first, propose/validate/publish; schedule generator stages scope/constraints/proposal/publish; student register filters and authorized profile; admissions workflow class/guardian; document status queues; school-year readiness checklist and safe close/archive; human-readable audit; separate settings and tools; formalities queue by actionable state, direct day-based excuses, request detail and history.

## Q01 — release gates (P0)
All existing backend/security tests, full CI, native browser tests, screenshot inspection at 320/360/390/430/768/1024/1440/1920, long names, large classes, empty states, large text, dark mode. Assert header geometry, no overflow, stable shell/focus/scroll, keyboard, click-outside, visible actions, loading and network errors. Real iOS/Android, screen reader and teacher/student usability required before acceptance. Goals (not measured): current lesson 0 clicks, latest grade 0–1, open lesson 1, verify attendance 1, change status 1, grade 2–3 after category, 30 grades <60s after metadata, assessment 3–4 plus title, whole-day excuse 3–4, close panel 1. No real student data until security/legal/operator gates in RELEASE_GATES.md.

## Baseline
PR #6 merged with all 3 CI jobs green on push and PR. Shell stabilized and teacher/family dashboards simplified, class/term app choice implemented. Remaining requirements above are not implied complete. Track exact code, tests and remaining gaps in V2_STATUS.md.
