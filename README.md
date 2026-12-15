# Text-to-SQL Agent

Ask questions about your data in plain English and get back the SQL, the results, and a plain-language explanation of what the query does.

Upload an Excel workbook, type a question like *"Total revenue in 2025 by region"*, and the app turns it into a SQLite query, validates it, runs it, and explains it in business-friendly language. If the model writes a query that fails, the error is sent back to the model so it can fix it. No SQL knowledge required.

![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-web%20app-black?logo=flask)
![SQLite](https://img.shields.io/badge/SQLite-3-blue?logo=sqlite&logoColor=white)
![LLMs via OpenRouter](https://img.shields.io/badge/LLMs-OpenRouter-6366f1)

---

## How it works

The model's SQL is never executed blindly. A validation and execution layer sits between the model and the database:

```
Question + schema
      │
      ▼
 SQL Generator (Mistral 7B)  ◀───────────────┐
      │                                       │ error message
      ▼                                       │ (up to 2 retries)
 Sanitize ─▶ Validate ─▶ Execute (read-only) ─┘ on failure
                                │
                                ▼ on success
                    SQL Explainer (Mistral 7B) ─▶ SQL + results + explanation
```

| Stage | File | What it does |
| --- | --- | --- |
| **Schema context** | `app.py` (`get_schema`) | Reads the live database and describes every table with column names and types, plus columns that appear in several tables (likely join keys). |
| **SQL Generator** | `agents/sql_generator.py` | Sends the question and schema to the model with a strict prompt (single SQLite `SELECT`, quote awkward column names, no positional `GROUP BY 1`, no named params) at temperature 0. |
| **Sanitizer** | `app.py` (`hard_sanitize_sql`) | Strips markdown fences, named parameters, stray colons, and `ORDER BY <n>` / `GROUP BY <n>` clauses that small models tend to produce. |
| **SQL Validator** | `agents/sql_validator.py` | Only a single `SELECT`/`WITH` statement is allowed, with no write or DDL keywords. Then SQLite compiles the query with `EXPLAIN QUERY PLAN`, which catches syntax errors and unknown tables/columns **before** it runs. |
| **Executor** | `app.py` (`answer_question`) | Runs the query on a **read-only** SQLite connection. |
| **Self-correction** | `agents/sql_generator.py` (`correct_sql`) | If validation or execution fails, the failed SQL and SQLite's error message go back to the model for a fixed query. Retried up to `MAX_CORRECTIONS` (2) times. |
| **SQL Explainer** | `agents/sql_explainer.py` | Describes the final query in simple business terms. |

Both models are called through the [OpenRouter](https://openrouter.ai) chat completions API, so one API key covers everything. By default both generation and explanation use `mistralai/mistral-7b-instruct`.

### What happens to wrong SQL

| Problem | What the app does |
| --- | --- |
| Markdown fences, `:param` placeholders, `ORDER BY 1` | Cleaned up by the sanitizer |
| Syntax error, unknown table or column | Caught by the `EXPLAIN` check, error sent back to the model, corrected query tried (max 2 retries) |
| Query compiles but fails at runtime | Same: error goes back to the model |
| Still failing after retries | A clear error is shown along with every failed attempt; nothing crashes |
| Not a plain `SELECT` (`DROP`, `DELETE`, multiple statements, ...) | Rejected immediately and **not** retried |
| Something unsafe slips through anyway | The read-only connection refuses to write |

The UI shows the final SQL, and, when a correction happened, the failed attempts with their errors.

---

## Features

- **Natural language to SQL** for SQLite
- **Excel upload (`.xlsx`)**: every sheet is imported as its own table
- **Schema-aware prompting**: column types and likely join keys are passed to the model
- **Validation before execution**, including a compile check against the real schema
- **Error-driven self-correction** of failed queries
- **Read-only query execution**
- **Plain-English explanation** of every successful query
- **Simple web UI** built with Flask and a single HTML template

---

## Quick start

### Prerequisites

- Python 3.9 or newer
- An [OpenRouter](https://openrouter.ai/keys) API key

### 1. Clone and install

```bash
git clone https://github.com/yashu25/text-to-sql-agent.git
cd text-to-sql-agent
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Set your API key

```bash
export OPENROUTER_API_KEY="your-key-here"      # macOS / Linux
# setx OPENROUTER_API_KEY "your-key-here"      # Windows (restart the terminal afterwards)
```

### 3. Run

```bash
python app.py
```

Open **http://localhost:5001** in your browser.

---

## Usage

The app starts with a small demo `sales` table (`region`, `product`, `revenue`, `year`, `month`), so you can ask questions straight away, or upload your own data.

1. **(Optional) Upload an Excel file.** Each sheet becomes a table; sheet names are lowercased and spaces become underscores. The detected schema is shown on the page.
2. **Ask a question** and press *Generate*.
3. **Read the output**: the generated SQL, an explanation, and the result as a table.

**Example questions:**

- *Total revenue in 2025 by region*
- *Which product has the highest total revenue?*
- *How many sales were there in each month?*

> **Tip:** Descriptive column names give much better SQL. The model only sees table and column names and types, not your data.

---

## Project structure

```
text-to-sql-agent/
├── app.py                   # Flask app: schema builder, sanitizer, Excel importer, generate→validate→execute→correct loop
├── agents/
│   ├── sql_generator.py     # Question + schema -> SQL, and SQL + error -> corrected SQL
│   ├── sql_validator.py     # Static safety checks + EXPLAIN-based schema check
│   ├── sql_explainer.py     # SQL -> plain-English explanation
│   └── explainer.py         # Unused placeholder
├── db/
│   └── setup_db.py          # Creates db/sample.db with the demo `sales` table
├── templates/
│   └── index.html           # Web UI
├── static/
│   └── style.css            # Styling
├── uploads/                 # Uploaded Excel files are saved here
└── requirements.txt         # flask, requests, pandas, openpyxl
```

`db/sample.db` is created automatically the first time the app starts. Uploading an Excel file imports its sheets into that same database.

---

## Configuration

| Setting | Where | Default |
| --- | --- | --- |
| `OPENROUTER_API_KEY` | environment variable | required |
| `SQL_MODEL` | environment variable | `mistralai/mistral-7b-instruct` |
| Explanation model | `agents/sql_explainer.py` | `mistralai/mistral-7b-instruct` |
| Max correction retries | `MAX_CORRECTIONS` in `app.py` | `2` |
| Host / port | bottom of `app.py` | `0.0.0.0:5001` |
| Database file | `DB_PATH` in `app.py` | `db/sample.db` |

To try another generation model, set `SQL_MODEL` to any model ID on [OpenRouter](https://openrouter.ai/models), for example:

```bash
export SQL_MODEL="meta-llama/llama-3.1-8b-instruct"
```

---

## Known limitations

- **Small models make mistakes.** A 7B model can still produce wrong or irrelevant SQL for complex questions. Self-correction fixes queries that *fail*, but not queries that run and return the wrong answer, so check the generated SQL before trusting the numbers.
- **Relationships are inferred, not declared.** Excel files have no foreign keys, so "possible join keys" are just columns with the same name in several tables.
- **Single shared database.** All uploads go into one `db/sample.db`, and a sheet with the same name as an existing table replaces it. Built for single-user, local use.
- **Sanitizer is blunt.** It removes colons everywhere, including inside string literals (e.g. `'10:30'`).
- **Development server.** `app.py` runs Flask's built-in server, which is not meant for production.

---

## Roadmap ideas

- Replace keyword checks with a real SQL parser (e.g. `sqlglot`)
- Evaluation set of question / expected-result pairs to measure accuracy
- Per-session databases for multi-user use
- CSV uploads and external databases

---

## Tech stack

Python · Flask · SQLite · pandas · openpyxl · requests · OpenRouter (Mistral 7B)
