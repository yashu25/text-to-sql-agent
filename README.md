# Text-to-SQL Agent

Ask questions about your data in plain English and get back the SQL, the results, and a plain-language explanation of what the query does.

Upload an Excel workbook, type a question like *"Total revenue in 2025 by region"*, and the app turns it into a SQLite query, runs it, and explains it in business-friendly language. No SQL knowledge required.

![Python](https://img.shields.io/badge/Python-3.9%2B-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-web%20app-black?logo=flask)
![SQLite](https://img.shields.io/badge/SQLite-3-blue?logo=sqlite&logoColor=white)
![LLMs via OpenRouter](https://img.shields.io/badge/LLMs-OpenRouter-6366f1)

---

## How it works

Each question flows through a small three-stage pipeline:

```
Question ──▶ SQL Generator ──▶ SQL Validator ──▶ Execute on SQLite ──▶ SQL Explainer
              (Llama 3.1 8B)    (safety check)                          (Mistral 7B)
```

| Stage | File | What it does |
| --- | --- | --- |
| **SQL Generator** | `agents/sql_generator.py` | Sends your question plus the detected table schema to an LLM and asks for a single SQLite `SELECT` query. Model: `meta-llama/llama-3.1-8b-instruct`, temperature 0. |
| **SQL Validator** | `agents/sql_validator.py` | Rejects any query containing `delete`, `update`, `insert`, `drop` or `alter`. |
| **SQL Explainer** | `agents/sql_explainer.py` | Asks an LLM to describe the query in simple business terms (what data, what calculation, what the result means). Model: `mistralai/mistral-7b-instruct`, temperature 0.3. |

Both models are called through the [OpenRouter](https://openrouter.ai) chat completions API, so a single API key covers everything, and swapping models is a one-line change.

---

## Features

- **Natural language to SQL** for SQLite
- **Excel upload (`.xlsx`)**: every sheet is imported as its own table, and the detected schema is shown in the UI
- **Safety checks** before anything is executed (see [SQL safety](#sql-safety))
- **Plain-English explanation** of every generated query
- **Graceful errors**: if the SQL fails to run, the error is shown instead of crashing the page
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

The app reads the key from the `OPENROUTER_API_KEY` environment variable.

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

1. **Upload an Excel file.** Click *Choose file*, pick an `.xlsx` workbook, and press *Upload Excel*. Each sheet becomes a table (sheet names are lowercased and spaces become underscores). The detected schema appears on the page.
2. **Ask a question.** Type it into the question box and press *Generate*.
3. **Read the output.** The page shows the generated SQL, a plain-English explanation, and the query result.

**Example questions** (for a workbook with a sales sheet):

- *Total revenue in 2025 by region*
- *Top 5 products by revenue*
- *How many orders were placed in each month?*
- *Average revenue per product*

> **Tip:** The more descriptive your column names are, the better the generated SQL will be. The model only sees table and column names, not the data itself.

---

## Project structure

```
text-to-sql-agent/
├── app.py                   # Flask app: routes, Excel importer, SQL sanitizing and execution
├── agents/
│   ├── sql_generator.py     # Question + schema -> SQL (Llama 3.1 8B via OpenRouter)
│   ├── sql_validator.py     # Blocks write / destructive statements
│   ├── sql_explainer.py     # SQL -> plain-English explanation (Mistral 7B via OpenRouter)
│   └── explainer.py         # Unused placeholder
├── db/
│   └── setup_db.py          # Creates db/sample.db with a small demo `sales` table
├── templates/
│   └── index.html           # Web UI
├── static/
│   └── style.css            # Styling
├── uploads/                 # Uploaded Excel files are saved here
└── requirements.txt         # flask, requests, pandas, openpyxl
```

`db/sample.db` is created automatically the first time the app starts. Uploading an Excel file imports its sheets into that same database.

---

## SQL safety

Generated SQL passes through several layers before it touches the database:

1. **Prompt rules**: the generator is told to produce one `SELECT`, quote column names containing spaces or hyphens, and avoid positional `GROUP BY 1` / `ORDER BY 1` and named parameters.
2. **Validator**: queries containing `delete`, `update`, `insert`, `drop` or `alter` are rejected with an error.
3. **Reserved word guard**: queries using `table` as an identifier are rejected.
4. **Hard sanitizer**: strips markdown code fences, named parameters (`:name`), stray colons, and `GROUP BY <n>` / `ORDER BY <n>` clauses that small models tend to produce.
5. **Safe execution**: the query runs inside a `try/except`, and any SQLite error is returned to the page rather than raised.

---

## Configuration

| Setting | Where | Default |
| --- | --- | --- |
| `OPENROUTER_API_KEY` | environment variable | required |
| SQL generation model | `agents/sql_generator.py` | `meta-llama/llama-3.1-8b-instruct` |
| Explanation model | `agents/sql_explainer.py` | `mistralai/mistral-7b-instruct` |
| Host / port | bottom of `app.py` | `0.0.0.0:5001` |
| Database file | `app.py` | `db/sample.db` |

To use a different model, change the `"model"` string in the relevant agent file to any model ID listed on [OpenRouter](https://openrouter.ai/models).

---

## Known limitations

- **Upload before asking.** The schema is kept in memory and starts empty on every launch, so the bundled demo `sales` table is not described to the model until you upload an Excel file. Re-upload after restarting the server.
- **Single shared database.** All uploads go into one `db/sample.db`, and a sheet with the same name as an existing table replaces it. The schema is held in a global variable, so this is built for single-user, local use rather than multiple concurrent users.
- **Keyword-based validation.** The validator checks for forbidden words anywhere in the query, so a column named something like `updated_at` would be rejected, and it is not a full SQL parser. Treat it as a basic guardrail, not a security boundary, and don't point the app at data you can't afford to lose.
- **Small models make mistakes.** 7B/8B models can produce wrong or invalid SQL for complex questions. Check the generated SQL before trusting the numbers.
- **Development server.** `app.py` runs Flask's built-in server, which is not meant for production.

---

## Roadmap ideas

- Pass the demo database schema automatically at startup
- Per-session databases for multi-user use
- Proper SQL parsing (e.g. `sqlglot`) in place of keyword checks
- Retry loop that feeds SQL errors back to the model for self-correction
- Support for CSV uploads and external databases

---

## Tech stack

Python · Flask · SQLite · pandas · openpyxl · requests · OpenRouter (Llama 3.1 8B, Mistral 7B)
