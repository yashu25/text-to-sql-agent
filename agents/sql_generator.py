import os
import requests

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Model used for SQL generation and correction. Override with the SQL_MODEL
# environment variable, e.g. SQL_MODEL=meta-llama/llama-3.1-8b-instruct
DEFAULT_MODEL = "mistralai/mistral-7b-instruct"

SYSTEM_PROMPT = "You generate STRICT SQLite-compatible SQL queries."

RULES = """CRITICAL SQLITE RULES (MUST FOLLOW):
- Use ONLY table and column names from the schema
- If a column name contains spaces, hyphens, or brackets, ALWAYS wrap it in double quotes
  Examples:
  - "Price per Unit (in INR)"
  - "Order-ID"
  - "Sub Category"
- NEVER use positional references like GROUP BY 1 or ORDER BY 1
- ALWAYS use explicit column names in GROUP BY and ORDER BY
- When combining tables, join them only on the columns listed as possible join keys
- NEVER use ':' or named parameters
- Generate ONLY one valid SQLite SELECT query
- No explanations
- No markdown
- No comments
- Output must run directly in sqlite3 without modification"""


def _call_llm(user_prompt):
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not set")

    model = os.environ.get("SQL_MODEL", DEFAULT_MODEL)

    try:
        response = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost",
                "X-Title": "Text-to-SQL-Agent",
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                # Deterministic output: same question + schema -> same SQL
                "temperature": 0,
            },
            timeout=30,
        )
        data = response.json()
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Network error calling OpenRouter: {e}")
    except ValueError:
        raise RuntimeError("OpenRouter returned a non-JSON response")

    if "choices" not in data:
        raise RuntimeError(f"OpenRouter API error: {data}")

    return data["choices"][0]["message"]["content"].strip()


def generate_sql(question, schema):
    prompt = f"""
You are an expert SQLite SQL generator.

Database schema:
{schema}

{RULES}

User question:
{question}

Return ONLY the SQL query.
"""
    return _call_llm(prompt)


def correct_sql(question, schema, failed_sql, error):
    """Ask the model to repair a query that failed validation or execution.

    The database's own error message is fed back so the model can fix the
    specific problem (wrong column, bad syntax, missing quotes, ...).
    """
    prompt = f"""
You are an expert SQLite SQL generator. A query you wrote failed and must be fixed.

Database schema:
{schema}

{RULES}

User question:
{question}

Failed SQL:
{failed_sql}

SQLite error:
{error}

Fix the query so it answers the question and runs without this error.
Return ONLY the corrected SQL query.
"""
    return _call_llm(prompt)
