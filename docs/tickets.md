# כרטיסים — Studio Copilot

האפיון מפורק לכרטיסים שאדם זר יכול לבדוק, בשלוש אבני דרך. כל כרטיס הופך לכרטיס משימה (Issue) בלוח של הפרויקט בגיטהאב, עם שלוש עמודות: לביצוע, בתהליך, בוצע. הסקריפט scripts/create_issues.sh יוצר אותם.

מבנה: **כותרת** · תווית · סיימנו כש...

## אבן דרך v1 — סוכן וכלים

1. **Project skeleton: config from env, .env.example, .gitignore** · chore · settings load from .env without overriding real env vars; .env is not tracked.
2. **SQLite schema and seed from data/** · feature · leads has 15 rows and packages has 6 after the first start; a second start does not duplicate.
3. **leads_query tool** · feature · count, list and total_amount match the data; unknown metric or stage returns an error, not an exception.
4. **lookup_package tool** · feature · partial match; unknown name returns known_package false.
5. **log_followup tool with dedup, past-date and closed-lead rules** · feature · same lead and date twice is one row; past date is needs_a_look; closed lead is refused.
6. **Agent loop with tool rounds (max 6) and a runs row per turn** · feature · tokens, cost and tools are recorded; a tool error goes back as is_error; an API error does not crash.
7. **System prompt with today's date and the stage list** · feature · the prompt names today's date and the five stages.
8. **Terminal chat with team password** · feature · wrong password exits; no APP_PASSWORD refuses to start.

## אבן דרך v2 — בדיקות, הערכות והגבלות

9. **Tests with a scripted fake model** · chore · pytest runs with no key and no network, in seconds.
10. **Per-user hourly limit** · feature · the 31st message in an hour is refused without calling the model.
11. **Daily spend cap from the runs table** · feature · at the cap the chat says "נחזור מחר" without calling the model.
12. **Cost per run from a price table** · feature · cost_usd on every run; unknown model costs 0 with a warning.
13. **Eval cases and runner** · chore · python -m evals.run grades 12 cases and appends to evals/history.csv.
14. **Eval grader tests** · chore · the grader's checks have their own unit tests.
15. **CI gate: tests on every PR, evals when the key is set** · chore · a failing test blocks the merge; evals skip cleanly without a key.

## אבן דרך v3 — הכנה להעלאה (השיעור הבא)

16. **Morning digest command** · feature · one message with today's follow-ups and yesterday's spend.
17. **Web chat page** · feature · works on a phone width; same agent and limits.
18. **Postgres instead of SQLite when DATABASE_URL is set** · feature · same tests pass against both.
19. **Health endpoint and Railway config** · chore · GET /health returns 200 when the database and key are reachable.
20. **runbook.md** · chore · an entry for each failure: app down, 429, key leaked, wrong rows, restore.

## נוסף תוך כדי עבודה

21. **Compare claude-opus-5-6 against claude-opus-5-5 with the evals** · chore · both models run the same 12 cases; the result and the decision are in architecture.md section 9.
