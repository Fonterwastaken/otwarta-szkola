# Skedio V4 — launch go/no-go

## Current facts, not approvals
- Candidate: PR #13, `redesign/boardui-v4`, based on the V3 stability/announcements PR #12. Do not treat either draft as merged.
- Reference `b168881`: green Skedio CI. `b8d2974`: 5/6 jobs green; full-engineering failed in the old registry dropdown locator (139 tests attempted). The regression test is repaired to exercise the visible control and verify the actual filtered rows, not programmatically bypass selection. New changes require a fresh exact-SHA six-job result.
- Render service `skedio-preview` is configured as Free, Frankfurt, `main`, deploy after checks pass, health `/api/ready`. Render reports live SHA `3a49e17262acb27c9157605741ff05e0360b38c6` at https://skedio-preview.onrender.com (V3, not BoardUI V4). Direct HTTP readiness/version could not be verified in this review. Do not claim V4 is live.
- Repository root LICENSE and npm lockfile are absent; upstream MIT notices are present under vendor/boardui. SECURITY.md exists but does not establish a configured private reporting channel.
- Design is staged: original Button/Chip/Counter recipes, real Select/SegmentedControl, source-derived Input/Textarea and native date/time, multi-recipient, dialogs, tables and route tabs. Full React rewrite is not a public-preview gate if native flows pass acceptance. Do not claim every control runs original React.

## Public synthetic demo — launch blockers
| Gate | Exit evidence |
|---|---|
| P0 engineering | All six CI jobs green on exact final candidate; no skipped tests or weakened assertions. Keep original full test suite, permissions, browser regressions. |
| P0 visual | Inspect exact candidate screenshots for all six roles, all routes, lesson tabs, grades, messages, registry, drawers, date/multi-select, dark and large-text. Check real narrow/mobile widths and fix only observed failures. |
| P0 human | A13/A14 in FINAL_RELEASE_CHECKLIST.md: physical Safari/Chrome and assistive technology; 3 teachers, 3 students/parents, 1 secretary, 1 director complete synthetic tasks unaided. No lost drafts or permissions regressions. |
| P0 deployment | Resolve PR #12/#13 ancestry, review and merge approved candidate, verify main CI, exact live SHA and HTTPS readiness, tenant isolation, free-host cold start and rollback. Record verified artifact and deployed SHA. |
| P0 ownership | Rights-holder approval of source publication/license; private vulnerability reporting enabled or verified private security contact, named incident owner, rollback/disable procedure. |
| P1 reproducibility | Generate and review npm lockfile on a trusted network, use npm ci in CI and both Docker images, run dependency/security audit; never invent lockfile. |
| P1 feedback | Confirm fictional-data labeling, feedback channel, and small pilot recruitment. Monitor actual task completion and error reports; avoid adding speculative features. |

## Real school data — separate, blocked
Existing G2–G7 in RELEASE_GATES.md remain mandatory: legal operator, school agreement/DPIA, independent security audit, actual authentication and role provisioning, tenant/guardian historical access, encrypted database backup and restore, retention and official MEN document/schema/signature validation, operational incident response and realistic school acceptance/load. Push/offline and real binary attachments need separately reviewed infrastructure. Free Render demo is not a production journal.

## Scope freeze
Do not start a fifth redesign because of subjective style changes. First close concrete acceptance failures. Preserve fast teacher flows, student/parent overview, registry filters, communication and keyboard navigation. New features require evidence from school users. A public synthetic demo does not authorize real data.

## School conversation candidate — 15 December 2026
PR #12 exact head db911a7 is green and is an ancestor of the V4 branch (zero commits behind at b90f88d). The latter head passed free-host and preview-tls; its Chromium/Firefox UX test incorrectly expected aria-pressed on a React Aria radio. The correction tests aria-checked on both options and still checks native form values, with matching selected-state CSS. Full candidate acceptance remains open. Use the already deployed V3 as a fallback for moderated synthetic demonstrations, not as evidence of V4 acceptance. See [school demo protocol](SCHOOL_DEMO.md). Do not use real pupil data.

## Final experience follow-up
Reference 57036f7: all six jobs green, exact run 49177267031. This follow-up retains the current class tab when selecting its already-active sidebar item, gives keyboard focus to newly rendered local tabs, restores calendar view/filter and grade/settings view in history, restores message-list focus by thread rather than the possibly obsolete representative message ID, shows last subject grade (with draft/date label) next to lesson roster and suppresses unauthorized grade-entry actions. Family results explicitly exclude unpublished entries. QA asserts roster coverage and active class continuity. Fresh exact-SHA checks and visual review remain mandatory; no production deployment authorized by this document.
