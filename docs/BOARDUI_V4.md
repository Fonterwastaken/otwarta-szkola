# Skedio V4 — BoardUI migration
Upstream: https://github.com/BoardUI/boardui/tree/c87984b6bb7cb691a1cd560e9ae2a75a7ffb6c89 (MIT). Tailwind primitive tokens: v4.1.18 (MIT). Original notices under vendor/boardui. No paid templates, Pro source or assets.

## What is implemented
Skedio is native JavaScript/Python, not React. Exact upstream theme, typography and native-compatible button utilities are converted reproducibly by scripts/build_boardui.py. The app uses a native DOM bridge of the upstream visual recipes (Button, Chip, Counter, Input, Select, Dropdown, Tabs, SegmentedControl, Table, Modal, Drawer, FileUpload, Checkbox, Switch, Avatar, Textarea). The original upstream Button, Chip and Counter components are now used by a build-time React server renderer; native buttons and chips use those generated HTML templates. The account Select is the actual upstream React Aria component in a controlled React island. Other UI components remain source-based native adaptations. This is a staged migration, not a full React rewrite. Existing actions, draft/receipt behavior, focus, top-layer popover, permission and API contracts remain. BoardUI blue replaces HeroUI violet; no HeroUI CSS loaded. Primary gradient stops are darker for white-text contrast and touch targets retain 44px. System typography remains Inter if locally available, otherwise system sans. No external font or CDN request.

## Component and route mapping
- Shell/navigation/More: neutral canvas, selected navigation/counters and menu grouping.
- Dashboard, landing, personal planner and communication: surfaces, typography, blue primary, semantic status colors.
- Plan, lesson, exams, tasks: calendar-event tokens, inputs, segmented controls, tabs; existing calendar/attendance and date behavior.
- Grades, results, registry, documents, year, requests, substitutions, audit, admin: table/status/field/action recipes.
- Popup/drawer/command palette: BoardUI surfaces and menu geometry; native modal focus.
- QA: exact generated source check, rendered primary gradient, BoardUI stylesheet present and HeroUI absent, existing multi-role browser, geometry, attachment, color contrast, full engineering, HTTPS and hosting gates.

## Remaining
Executing upstream React components requires a frontend build, React Aria and controlled component lifecycle. Migrate one route at a time (shell and primitives, calendar/lesson, grades/attendance, communication, registry/admin), compare existing workflow tests, preserve drafts and keyboard interactions. This PR does not claim that migration is completed. Exact-SHA visual review, physical-device tests and full green CI still required before production.

## Genuine React component build
Run `npm install --no-audit --no-fund --ignore-scripts --package-lock=false && npm run build:boardui`. It produces the runtime JS, upstream Tailwind utilities (no second reset) and static Button/Chip/Counter recipes. CI and both Docker images build those assets; the checked-in stubs only support Python-only development. Direct npm dependencies are pinned; transitive lockfile generation and full runtime migration of other interactive controls remain open. No user data or API keys enter the build. QA requires an actual mounted BoardUI Select and a real actor change via its listbox, and checks server-rendered Button markup. Existing hidden native role value remains the single data model so current test and form contracts continue working.
