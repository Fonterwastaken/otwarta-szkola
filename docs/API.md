# v0.9 API changes

Synthetic preview drafts use optimistic versioning (`base_version` on mutation, `version` in responses). Stale changes return HTTP 409 with current draft information; the UI requires explicit local/server selection. Deleted drafts have tombstones, so old writes cannot resurrect them. Session validity is rechecked in the storage transaction; revoked sessions return 401. Only a configured private reverse-proxy peer is trusted to supply forwarding IP. Do not enable on unreviewed deployment. No real pupil data.

# v0.8 command additions

All commands use the existing `/api/command` contract and transactional authorization. Synthetic mode only; fields are not legal documentation.

| Action | Caller | Payload / invariant |
|---|---|---|
| `curriculum_save` | Assigned teacher | `group_id,subject_id,title,order,planned_hours,id?,version?` — unique active order, same assignment on edit. |
| `curriculum_archive` | Owner teacher | `id,version`; history retained. |
| `save_lesson` | Assigned teacher | Optional `curriculum_id` (same teacher/group/subject); omit preserves previous link, `null` unlinks. |
| `form_template_save` | Director | `id?,version?,title,audience,route,fields`; 1–6 fields `{label,kind:text/yesno,required}`. |
| `form_template_disable` | Director | `id,version`; already submitted forms still resolve. |
| `form_submit` | Authorized family | `template_id,version,student_id,answers`; keys defined by schema; immutable snapshot. |
| `decide_request` (custom) | Current workflow role | `id,version,status,reason?`; reason mandatory for rejection, two-stage routing preserves decision history. |
| `guardian_access` | Secretary | `guardian_id,student_id,grant,reason,revision`; explicit grant/revoke, revoke sessions and clear demo drafts. |
| `document_publish` / `document_withdraw` | Director | `id,version,reason?`; withdrawal requires reason. No official signature. |
| `generate_schedule` | Director | Optional `scope_group`; same cycle required, freeze every other group's current slots/rooms and existing explicit locks. Read-only preview. |
| `send_message` | Authorized sender | Optional bounded binary attachments require `SKEDIO_SCAN_BINARY=1`, ClamAV and clean scan; PDF/DOCX/XLSX only. |
| `download_attachment` | Participant | TXT `{text,...}`; binary `{data,mime:application/octet-stream,...}` after digest verification. |

Earlier contract follows.

# Skedio API — v0.7 synthetic staging contract

The HTTP API is same-origin JSON, with an opaque HttpOnly session cookie. This document is not a production public API or an OpenAPI conformance claim. All mutations are authorized and validated by the server, not by navigation visibility. Use synthetic data only. Responses normally contain `state` (the caller's scoped projection) and `result`. Invalid commands return HTTP 400; expired sessions 401; overload 503; server errors 500. Mutations can carry `request_id` (8–100 characters) to deduplicate retried identical requests within the bounded receipt history. A reused ID with different content fails. Versioned writes require the exact current revision/version indicated below. No automatic replay of official writes while offline.

## Transport

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health`, `/api/ready` | Process mode and DB readiness |
| GET | `/api/config` | Enabled login mechanisms; synthetic demo account labels only |
| POST | `/api/demo-login` | `{user}`; only synthetic demo mode |
| POST | `/api/login` | `{tenant,user,password}`; authenticated test mode |
| POST | `/api/logout` | Revoke current session |
| GET | `/auth/start`, `/auth/callback` | Optional configured OIDC staging flow |
| GET | `/api/revision` | Scoped current school revision; no records returned |
| GET | `/api/state` | Role-scoped school view |
| GET | `/api/calendar?week=YYYY-MM-DD` | Role-scoped week; Monday only |
| GET / POST | `/api/drafts` | Synthetic SQLite drafts; POST `{scope,key,value}`; `null` deletes |
| POST | `/api/demo-reset` | Delete only current isolated demo workspace |
| POST | `/api/command` | `{action,data,request_id?}`; server-authorized operation |

## New commands

| Action | Caller | Data and invariant |
|---|---|---|
| `grading_policy` | Director | `subject_id,revision,retake,thresholds,convert_points`; rules `all/replace/best`, six increasing integer percentage thresholds starting at 0. No retroactive reinterpretation. |
| `save_grade` | Assigned teacher | Existing grade fields plus optional `retake_of` (original published grade ID). One linked retake per original, same pupil/group/subject/teacher. Correction requires current `id,version`; relation and historical point threshold snapshot cannot be replaced. |
| `save_lessons_batch` | Assigned teacher | `rows`: 1–20 unique `{plan_id,date,topic,attendance,version?}`. Every row goes through ordinary lesson validation. All or none. |
| `requirement_pattern` | Director | `group_id,subject_id,hours_A,hours_B,revision`; 0–20 per week; sum must be positive. Weekly generation rejects unequal assignments. |
| `generate_schedule` | Director | `cycle:weekly/ab,priority:balanced/teacher/student`. Returns feasible/limit/unavailable/infeasible result, plan metrics, optional simple diagnostics. Read-only. |
| `publish_schedule` | Director | `revision,cycle,lessons`. Independent validation of both week patterns, locks, hard constraints and history. |
| `organization_report` | Director | `{}`. Assigned teaching hours A/B, average, teacher loads and simple capacity checks. Not an official organization sheet. |
| `schedule_diagnostics` | Director | `pattern:all/A/B`. Necessary conditions only, not a proof of feasibility. |
| `assessment_alternatives` | Assigned teacher | `group_id,subject_id,date,id?`. Up to five future school days below the assessment load limit. Not a guarantee of teacher availability or a reserved date. |
| `request_batch` | Parent | `student_id,lesson_ids,body` (1–40 distinct absences). Every request validates existing absence, authorized active child and duplicate request rules. Atomic. |
| `leave_school` | Secretary | `student_id,revision,confirm,reason`. Requires exact name confirmation, no pending transfer/requests/grade drafts and no current-week documentation/substitution or later plan. Historical records retained; current group membership removed. Complex cases require a separate supervised workflow not yet built. |

Existing commands and validations remain in `server.py`, `extensions.py` and `school_year.py`. `tests/` contains executable examples. A versioned OpenAPI description, externally supported clients and backwards-compatible API policy remain release work.
