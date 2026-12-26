# Runbook

## Start and stop
- Start: `python app.py`, then open http://127.0.0.1:8050
- Stop: press Ctrl+C in the terminal

## Refresh the data
1. Stop the app.
2. `python -m partnerlens.build` (data, checks, database, reports)
3. Read the counts it prints, then open the Data quality tab.
4. `python -m pytest -q` before trusting any figure.

The build creates synthetic data. To use other data you would replace `generate.py`.

## When a concentration breach is flagged
1. A named person reviews it. The system takes no action.
2. Check the Data quality tab for held-back rows that could move the share.
3. Record the decision and reason outside this tool.

## Changing a limit
Edit `LIMITS` in `partnerlens/config.py`, then run the tests. Two tests expect the current
breaches, so update them and `eval/make_questions.py` on purpose, not by accident.

## Checking an answer
Every answer is in `logs/audit.jsonl` with its time, question, engine, model, SQL and sources.
For a figure, run the logged SQL. For a report claim, open the cited PDF.

## Common problems
| Symptom | What to do |
|---|---|
| `Something went wrong: URLError` | The model server is not running. Start it, or clear `PARTNERLENS_LLM_URL`. |
| `Port 8050 is in use` | Close the other app using it. |
| `PermissionError` on the database | Stop the app before rebuilding. |
| Answer says "no fixed query" | Rules mode only knows some questions. Add a model, or rephrase. |
| Model answer withheld | It did not cite a retrieved passage. Read the reports directly. |
