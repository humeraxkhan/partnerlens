# PartnerLens: AI monitoring for underwriting partners

A small tool that helps a capital provider keep an eye on its underwriting partners (MGAs):
their premium, claims, quarterly reports and how concentrated the portfolio is.

**All data, companies and reports here are made up.**

Demo video: [demo.mp4](demo.mp4) (recorded in rules mode, with no language model)

## What it does

1. **Synthetic data:** 9 partners across Marine, Cyber, Property and Casualty, 2023 to 2025.
2. **Data-quality checks:** 18 problems are planted on purpose. The checks flag all of them.
3. **Reports with citations:** 36 short PDF reports and an assistant that cites file, page and section.
4. **SQL agent:** plain English to SQL, run on a read-only connection, then explained.
5. **Concentration rules:** line over 30%, region over 25% or partner over 20% is flagged
   `ESCALATE TO A HUMAN`. Fixed code does this. The AI never decides.
6. **Evaluation:** 45 questions with correct answers, against a non-AI baseline.
7. **Audit log:** every answer is written to `logs/audit.jsonl`.

## Run it

Needs Python 3.10 or newer.

```bash
pip install -r requirements.txt
python app.py                      # open http://127.0.0.1:8050
python -m pytest -q                # tests
python -m partnerlens.evaluate     # scores the baseline
```

## Add a language model (optional)

Any service with an OpenAI-compatible `/chat/completions` endpoint works, including a free
local one such as Ollama. In Windows PowerShell:

```powershell
ollama pull llama3.2:3b
$env:PARTNERLENS_LLM_URL="http://localhost:11434/v1"
$env:PARTNERLENS_LLM_MODEL="llama3.2:3b"
python -m partnerlens.evaluate --llm    # adds the model column to the results
python app.py
```

For a hosted service also set `$env:PARTNERLENS_LLM_KEY`. Never commit a key.

## Results so far

| | Baseline: fixed SQL + keyword search | App with no model: filtered retrieval |
|---|---|---|
| Correct out of 45 | 33 | 35 |

**No language model has been scored yet.** The model path is tested against a stand-in
server, which proves the plumbing works but says nothing about answer quality.
The full table and failure cases are in [docs/EVALUATION.md](docs/EVALUATION.md).

## How a question flows

```
question
  |-- asks for a decision?     -> refused, escalate to a human   (fixed rule)
  |-- about limits?            -> concentration rules            (fixed code)
  |-- about the reports?       -> search PDFs, answer, cite
  |-- anything else            -> SQL (model, or fixed queries), then explain
every answer -> audit log
```

## Files

- `partnerlens/generate.py`: the synthetic data and planted problems
- `partnerlens/quality.py`: checks, then loads only safe rows in USD
- `partnerlens/reports.py`, `rag.py`: PDF reports, search and citations
- `partnerlens/sql_agent.py`: the agent and its safety guard
- `partnerlens/rules.py`: concentration limits
- `partnerlens/baseline.py`: the non-AI comparison
- `partnerlens/assistant.py`, `audit.py`: routing and logging
- `partnerlens/evaluate.py`, `eval/`: scoring and questions
- `app.py`: the web app
- [RUNBOOK.md](RUNBOOK.md) and [LIMITS.md](LIMITS.md)

Built by Humera Khan · [LinkedIn](https://linkedin.com/in/humeraxkhan) · [GitHub](https://github.com/humeraxkhan)
