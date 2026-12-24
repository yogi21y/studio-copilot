#!/usr/bin/env bash
# Create the tickets in docs/tickets.md as GitHub Issues, with labels and milestones.
# Run once from the repo root after the repo exists on GitHub and `gh auth login`.
# On Windows, run it from Git Bash.
set -euo pipefail

for label in feature bug chore; do gh label create "$label" --force >/dev/null 2>&1 || true; done
for ms in "v1 agent and tools" "v2 tests evals limits" "v3 deploy prep"; do
  gh api -X POST "repos/{owner}/{repo}/milestones" -f title="$ms" >/dev/null 2>&1 || true
done

create() { # milestone, label, title, done-when
  gh issue create --milestone "$1" --label "$2" --title "$3" --body "Done when: $4" >/dev/null
  echo "created: $3"
}

M1="v1 agent and tools"; M2="v2 tests evals limits"; M3="v3 deploy prep"
create "$M1" chore   "Project skeleton: config from env, .env.example, .gitignore" "settings load from .env without overriding real env vars; .env is not tracked."
create "$M1" feature "SQLite schema and seed from data/" "leads has 15 rows and packages has 6 after the first start; a second start does not duplicate."
create "$M1" feature "leads_query tool" "count, list and total_amount match the data; unknown metric or stage returns an error, not an exception."
create "$M1" feature "lookup_package tool" "partial match; unknown name returns known_package false."
create "$M1" feature "log_followup tool with dedup, past-date and closed-lead rules" "same lead and date twice is one row; past date is needs_a_look; closed lead is refused."
create "$M1" feature "Agent loop with tool rounds (max 6) and a runs row per turn" "tokens, cost and tools are recorded; a tool error goes back as is_error; an API error does not crash."
create "$M1" feature "System prompt with today's date and the stage list" "the prompt names today's date and the five stages."
create "$M1" feature "Terminal chat with team password" "wrong password exits; no APP_PASSWORD refuses to start."
create "$M2" chore   "Tests with a scripted fake model" "pytest runs with no key and no network, in seconds."
create "$M2" feature "Per-user hourly limit" "the 31st message in an hour is refused without calling the model."
create "$M2" feature "Daily spend cap from the runs table" "at the cap the chat says back tomorrow without calling the model."
create "$M2" feature "Cost per run from a price table" "cost_usd on every run; unknown model costs 0 with a warning."
create "$M2" chore   "Eval cases and runner" "python -m evals.run grades 12 cases and appends to evals/history.csv."
create "$M2" chore   "Eval grader tests" "the grader's checks have their own unit tests."
create "$M2" chore   "CI gate: tests on every PR, evals when the key is set" "a failing test blocks the merge; evals skip cleanly without a key."
create "$M3" feature "Morning digest command" "one message with today's follow-ups and yesterday's spend."
create "$M3" feature "Web chat page" "works on a phone width; same agent and limits."
create "$M3" feature "Postgres instead of SQLite when DATABASE_URL is set" "same tests pass against both."
create "$M3" chore   "Health endpoint and Railway config" "GET /health returns 200 when the database and key are reachable."
create "$M3" chore   "runbook.md" "an entry for each failure: app down, 429, key leaked, wrong rows, restore."
create "$M2" chore   "Compare claude-opus-5-6 against claude-opus-5-5 with the evals" "both models run the same 12 cases; the result and the decision are in architecture.md section 9."
