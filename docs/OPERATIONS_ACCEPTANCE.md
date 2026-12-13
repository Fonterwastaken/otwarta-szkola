# Operations workflow acceptance — synthetic preview only

## Scope and invariants
- One canonical staged roster import. UTF-8 CSV (name,group_id), BOM accepted, at most 100 records; malformed rows, duplicates, unknown classes and capacity violations fail. Preview performs the same domain validation as commit on a disposable copy. Explicit commit checks the actor and revision; newer previews supersede earlier ones. Scoped roster JSON export is portable, not an official register or a full migration/backup format. No source-system external IDs or official document mapping yet.
- Unknown write outcome: retain the exact in-tab request ID and payload identity, block a different write until the same operation is confirmed, freeze modal fields during submission, warn before closing with unsaved drafts. Existing transactional receipts are bounded and session-local client recovery is not durable offline recovery. Do not equate this with a zero-loss guarantee across devices, reloads or receipt expiry.
- Substitution proposals: maximum coverage per slot using existing solver; recompute unpublished proposals only, revision and director permissions checked, publication requires review of selected rows (up to 100). Availability/qualification and conflicts checked again in transaction. Published changes never silently recalculated.
- Teacher: save-and-next is an explicit action; select next overdue unrecorded owned lesson in the currently viewed week, only after confirmation; normal save remains in current lesson. No invented attendance or automatic publishing.
- Work queues show counts and separate exceptions from proposals. No new module or AI dependence.

## Engineering regression evidence
Run full CI against the exact candidate SHA. Existing 130-test suite is augmented with malformed/BOM import, supersession, substitution recalculation and browser lost-response/staged-import cases. Do not mark accepted until actual run succeeds. Run cross-engine reflow and compare new screenshots. Previous reference does not certify candidate.

## Human validation (Package B)
Use synthetic accounts only. No coaching during tasks; count wrong actions, elapsed time, success and subjective friction. Compare with current workflow using equivalent synthetic examples.
| Role | Task | Acceptance target |
|---|---|---|
| Teacher | Open current lesson, change two exceptions, write topic, save, open next | Open 1 action; each attendance change 1 action; no lost entries; next opens after save |
| Teacher | Enter 30 results in a prepared column | Under 60 seconds after metadata, zero wrong pupils |
| Teacher | Network interruption after submission | Clear unconfirmed state, retry same payload, exactly one recorded change |
| Parent | Read latest grade, excuse one day | 0–1 actions for grade; 3–4 meaningful actions for excuse |
| Student | Find next lesson and due task | No search required on default surface |
| Secretary | Import 20 pupils incl. invalid row, repair and commit; export roster | No partial records; visible row error; review before commit |
| Director | Report multiple absences, inspect unresolved cases and selectively publish | No collisions; no auto-publication; explicit review |
| Director | Change availability and recalculate | Published substitutions unchanged; current proposals match constraints |

Recruit at least 5 teachers, 3 school leadership interviews, and 3 family participants; no claim of completion before recorded evidence. Record exact commit, browser/device, task, actual duration, errors, assistance, success and baseline. If participants fail, fix that task before expanding scope. Human acceptance and independent security/privacy/official-document/migration/PITR gates still separate. No real student data in the public preview.
