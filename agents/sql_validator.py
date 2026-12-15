import re
import sqlite3


class SQLValidationError(ValueError):
    """The generated SQL is wrong (bad syntax, unknown table/column, ...).

    These errors are worth sending back to the model for a correction attempt.
    """


class UnsafeSQLError(SQLValidationError):
    """The generated SQL is not a plain read-only query.

    These are NOT retried: the model is never asked to "try again" at a
    destructive statement.
    """


FORBIDDEN_KEYWORDS = (
    "insert", "update", "delete", "drop", "alter", "create", "replace",
    "attach", "detach", "pragma", "vacuum", "reindex", "truncate",
)

_STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")
_QUOTED_IDENT = re.compile(r'"(?:[^"]|"")*"|`[^`]*`|\[[^\]]*\]')


def _strip_literals(sql):
    """Blank out string literals and quoted identifiers so that keyword checks
    don't trip over data values or column names such as "Update Date"."""
    sql = _STRING_LITERAL.sub("''", sql)
    return _QUOTED_IDENT.sub('""', sql)


def validate_sql(sql, conn=None):
    """Validate a generated query before it is executed.

    1. Static checks: non-empty, a single SELECT/WITH statement, no write or
       DDL keywords (matched as whole words, so `updated_at` is fine).
    2. If a connection is given, ask SQLite to compile the query with
       EXPLAIN QUERY PLAN. This catches syntax errors and references to
       tables or columns that don't exist, without running the query.

    Returns the cleaned SQL, or raises SQLValidationError / UnsafeSQLError.
    """
    sql = (sql or "").strip().rstrip(";").strip()
    if not sql:
        raise SQLValidationError("The model returned an empty query.")

    body = _strip_literals(sql)

    if ";" in body:
        raise UnsafeSQLError("Only a single SQL statement is allowed.")

    if not re.match(r"(select|with)\b", body, flags=re.IGNORECASE):
        raise UnsafeSQLError("Only SELECT queries are allowed.")

    for word in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{word}\b", body, flags=re.IGNORECASE):
            raise UnsafeSQLError(f"Unsafe SQL detected: '{word}' is not allowed.")

    if conn is not None:
        try:
            conn.execute(f"EXPLAIN QUERY PLAN {sql}")
        except sqlite3.Error as e:
            raise SQLValidationError(str(e))

    return sql
