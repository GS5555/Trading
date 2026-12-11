# New chat starter (copy the text between the lines into the first message)

## Files to attach to the FIRST message (from the project folder `algo_command_center/`)
1. `SYSTEM_MASTER_BRIEF.md`
2. Only the file(s) for your task (see the table in section 14 of the brief). Examples:
   - chart or drawing change -> `dev_src/part2.js`
   - Strategy Studio engine -> `app/studio.py`
   - SL / trailing / profit lock -> `app/smart.py`
   - Fyers / Flattrade login -> `app/credentials.py`, `app/brokers/fyers.py`, `app/brokers/flattrade.py`
   - a menu page -> the matching `dev_src/part3a.js` / `part3b.js` / `part3c.js` / `part3d.js`
Do NOT attach: `frontend/index.html`, anything in `data_vault/`, the whole zip.

## First message (copy from here)
----------------------------------------
I am the owner of the "Algo Command Center" trading terminal (Windows, Python + web UI, version 0.6).
Read the attached SYSTEM_MASTER_BRIEF.md first; it explains the system, my requirements and how you must answer.
Rules: give CHANGES ONLY (file path, line to find, lines to put there), no long explanations, no new software unless you tell me,
edit dev_src parts (not frontend/index.html) and tell me to run python build_frontend.py. Mark anything untested.
I am on a free plan, so keep answers short and do one task at a time.

My task now: <write ONE task here, with exactly what you want to see on screen>

Attached files for this task: <list them>
----------------------------------------

## Tips so the free limit lasts
- One task per chat. When it is done, start a new chat (do not continue a long thread).
- Describe the result you want to SEE (screen/behaviour), not the whole history.
- Paste error text (not screenshots of long pages) and say which file/page.
- After a feature is added, ask: "update SYSTEM_MASTER_BRIEF.md sections 2 and 13" and save the new file over the old one.
- Keep a copy of the last working zip before applying any patch.
