import os
import requests

def explain_sql(sql):
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        return "Could not generate explanation (OPENROUTER_API_KEY not set)."

    prompt = f"""
You are a senior data analyst.

Explain the following SQL query in simple business-friendly language.
Do NOT repeat the SQL.
Explain:
- What data is being used
- What calculation is happening
- What the result represents

SQL:
{sql}
"""

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "mistralai/mistral-7b-instruct",
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3
            },
            timeout=30
        )
        data = response.json()
    except (requests.exceptions.RequestException, ValueError):
        return "Could not generate explanation."

    if "choices" not in data:
        return "Could not generate explanation."

    return data["choices"][0]["message"]["content"]
