# Human intervention log

This log covers human decisions, approvals and changes around Sage Pilot's work, and gaps where an approval was
expected but none exists. Times are local (−05:00).

**Identity caveat.** Git commits are authored "Philip John". Sage Pilot logged every request as user `anonymous`
because the local app has no sign-in. Neither record proves which person, or which AI coding assistant acting for them,
typed a prompt or edited a file. Where the actor cannot be shown, it is marked **NOT VERIFIED**.

| ID | Date and time | Intervention | Actor | Effect on Sage Pilot's work | Evidence | Status |
|---|---|---|---|---|---|---|
| H-01 | 2026-12-16 17:34 | Decision recorded: "Sage Pilot is the AI tool for analysis; Python verifies its numbers" | Commit author Philip John | Sets the rule that Sage numbers need script confirmation | commit `25db424`; `README.md` | VERIFIED (commit) |
| H-02 | 2026-12-17 09:37 | Extract builder and validation pipeline committed | Commit author Philip John | Produces the files later loaded into Sage | commit `7671f55` | VERIFIED (commit) |
| H-03 | 2026-12-17 23:26 | Extracts rebuilt from the repository copy of the data | NOT VERIFIED (file timestamps only) | These are the exact files Sage analysed | `evidence/extract_MANIFEST.txt`, `evidence/extract_hashes.txt` | VERIFIED event, actor NOT VERIFIED |
| H-04 | 2026-12-17 23:36 | 3 extracts loaded into Sage Pilot from the Desktop | A user of the local Sage UI (`anonymous`) | Starts all Sage activity (SP-001 to SP-003) | `evidence/sage_app_log_extract.txt` 23:36:24–46 | VERIFIED event, actor NOT VERIFIED |
| H-05 | 2026-12-17 23:50 | 4 questions from S1 re-asked in a new conversation (S2) | A user of the local Sage UI | Repeat run; identical numbers to S1 | `evidence/sage_chats.json` (S2) | VERIFIED event, reason NOT VERIFIED |
| H-06 | 2026-12-18 00:06–00:12 | **Sage Pilot code changed (uncommitted):** Sage now tells the model which columns have blanks and to compute ratios over the same rows (the margin fix, F-1); rounds money to 2 decimals; removes floating-point noise; fixes chart labels and long time-series charts | **NOT VERIFIED** (uncommitted; no author record) | S3 answers use the corrected margin definition: Internet 19.33% instead of 19.21%; profit-blank rows disclosed | `evidence/sage_pilot_code_change_2026-12-18.diff` (`parquet_assistant.py` 00:06:08, `analysis_reports.py` 00:12:59, `tests/test_parquet.py` 00:15:00); Sage restart at 00:08:41 in `sage_app_log_extract.txt` | VERIFIED change, author NOT VERIFIED |
| H-07 | 2026-12-18 00:09 | The same 4 questions re-asked on the changed code (S3) | A user of the local Sage UI | Confirms the fix; SP-018 to SP-021 | `evidence/sage_chats.json` (S3) | VERIFIED event, actor NOT VERIFIED |
| H-08 | (none) | **Approval of Sage answers: none recorded.** Sage marks a report as reviewed when it is previewed; all 18 reports show `reviewed = 0`. No answer was exported, e-mailed or committed. | none | Sage outputs are not yet approved for any deliverable | `evidence/sage_reports.json` (`reviewed_flag`) | Gap |
| H-09 | (none) | **Planned results checker missing.** `src/check_results.py` (plan, Day 2 16:00) does not exist; `reports/02_insights_memo.md` does not exist | none | No independent check of Sage numbers existed before this audit | repository tree; `evidence/project_git_log.txt` | Gap |
| H-10 | 2026-12-18 | **Independent re-computation of all 18 Sage answers** (18/18 MATCH, 17/17 derived figures MATCH) | This audit (Claude Code, at the user's request) | Closes H-09 for the 18 recorded answers only | `evidence/revalidation_results.json`, `validation_results.md` | VERIFIED, performed after the fact |
| H-11 | 2026-12-18 | Sage Pilot test suite run to test the new audit logger. Existing tests appended to `logs/app.log`, which rotated it to `app.log.1`. No line was changed; the hash is preserved. | This audit | None on the evidence | `evidence/sage_source_hashes.txt` | VERIFIED |

## Decisions still needed

1. **Approve or reject the Sage answers** before they are used in `reports/02_insights_memo.md`. Use SP-021 (costed-rows
   margin), not SP-013 or SP-017.
2. **Record who made the Sage Pilot code change in H-06** and commit it in `~/ai_sql_assistant` (or reject it).
3. **Turn on the Sage Pilot audit log** for the remaining Day 2–4 work so approvals and actors are recorded
   (see `README.md` → *Recording future activity*).
