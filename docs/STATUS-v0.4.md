# Skedio v0.4 — School lifecycle and workflow update

**Synthetic demonstration and engineering staging only. No official school records, real pupil data, or public deployment.** This is an incremental update of the delivered v0.3 ZIP; no source files were obtained from or pushed to GitHub during this build.

## Implemented in this release
- New dedicated `Rok szkolny` workspace for teacher, director, secretary, parent and student, using the existing UI components and common state projection.
- Annual classification completeness report, bulk teacher classification with atomic rollback, director-entered conduct grades with optimistic versions, scoped report previews, explicit promotion/repetition/graduation/departure decisions, confirmation of exact year and revision before closing. These are synthetic processes and not a determination of Polish legal eligibility or authority.
- Immutable-in-application year snapshot (SHA-256 integrity digest; not a qualified electronic signature), controlled start of the next year, previous years accessible to the relevant student or guardian; new year has no grades, lessons or inherited teaching assignments. Students leaving the school remain in the register for historical access. Earlier snapshots are readable but cannot drive rollover.
- Class creation, semester boundary, teaching assignments and room/qualification checks. Explicit calendar days and date ranges without lessons; historical documentation protected. Date-based future absences, matching available substitute teachers per slot, batch publishing with rollback, correction of already published substitutions, recorded-hours CSV. Changes to recurring lessons create a future schedule version, preserving earlier schedules and documented lessons. A/B week patterns and multi-building travel are not implemented.
- No fabricated official certificates: annual classification summary is JSON, marked non-official; existing MEN-style internal XML remains non-official. Archive does not constitute legal archiving.
- Improved UX: teaching assignments are independent of selected week, dedicated year navigation, current-week navigation, corrected weekend dashboard, role list from synthetic server config (fresh seed now has all five teaching accounts), confirmation dialogs, mobile decision forms, visible closed-year status, scoped annual history.
- CP-SAT model improvement: cohort-equivalent student occupancy constraints, retaining weighted gap objective and independent validation. Large schools fail explicitly if OR-Tools is unavailable. Actual OR-Tools execution and 800-pupil benchmark remain unverified.
- Additive entity table migration on startup (`conduct`, `calendar_days`, `promotion_decisions`). Old SQLite data retained; old demo accounts are not automatically supplemented. Fresh synthetic database needed for all seeded teaching accounts.

## Verification
See `evidence/local-check-v04.txt`, `evidence/full-check-v04.txt`, and `evidence/browser-v04.txt`. Local suite covers the previous tests plus year lifecycle, report boundaries, bulk rollback, future substitutions, schedule version preservation, calendar ranges, new classes, and a Node VM rendering smoke test. VM rendering is not a layout or browser interaction test. Chromium attempt fails at initial navigation (`ERR_BLOCKED_BY_ADMINISTRATOR`). PostgreSQL and CP-SAT not installed. Full acceptance command exits 2. No live IdP, real MEN mapping, or remote CI run is claimed.

## Remaining mandatory gates
| Area | Remaining work |
|---|---|
| Infrastructure P0 | Real PostgreSQL RLS integration tests, normalized model + versioned migrations + separate DB role; actual CP-SAT performance on large schools; full Playwright runs; live IdP/MFA/passkeys |
| Documentation P0 | Download and review official MEN package from gov.pl; map all required fields and journal types; validate against actual XSD; signed archive and official report card forms; legal review |
| Year and scheduling P1 | Actual legal classification/behavior authority, non-numeric and special classification cases, historical guardian authority, appeals and corrections; complete curriculum/organizational sheet, A/B weeks and travel time, complete hours/payroll model; transfer roster history and full migration formats |
| Communications P1 | Push, attachments with malware screening, delivery retry, privacy/quiet hours |
| Offline P1 | Approved device controls, encrypted persistent drafts, safe conflict resolution; current shell cache is not an offline journal |
| Operations P1 | PostgreSQL backup/restore/PITR, monitoring/SLO, redundancy, retention, full privacy/record/field control, DPIA, independent security and accessibility audit |
| Public demo P1 | Isolated per-visitor data and automatic reset/expiry before publishing publicly; this version still uses shared local demo tenant |
| Public integration P2 | Credentials and agreements for SIO/RSPO, mObywatel, Junior, Węzeł Krajowy |

## Source and release decisions
Official MEN package page: https://www.gov.pl/web/edukacja/dzienniki-elektroniczne (lists 20260904_dzienniki.zip). The attachment was inaccessible from the web tool, and DNS lookup failed in the local container. Do not mark the export official. Python/SQLite/vanilla JS stack retained; no unnecessary rewrite. Licensing decision still pending rights holders (EUPL-1.2 recommendation); no claim of an issued open-source license. Previous GitHub write attempts returned 403; this local release does not claim updated remote access.
