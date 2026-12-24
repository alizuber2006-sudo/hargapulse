"""The safety rules for "Ask HargaPulse". They are enforced here, in code, not by asking the AI nicely.

DuckDB first turns the query into a tree of parts. Every part must be on a short list of allowed
things, so anything we did not think of is refused too. The rules:

  1. one SELECT, reading only the approved tables
  2. only common functions: nothing that opens files, reaches the network or reads settings
  3. every value shown must come from a column. A number typed into the query is refused, unless it
     is plain arithmetic (0, 1, 2, 100) or a quantity from the question ("3 chickens") that is
     multiplied by a column
  4. a limit on rows, time and memory

The database itself is also locked: see open_tables() in ask_data.py.
"""

import json
import re
import threading

import duckdb
import pandas as pd

from hargapulse.ask_data import TABLES

MAX_ROWS = 200
MAX_SECONDS = 3
MAX_SQL_LENGTH = 3000
PLAIN_NUMBERS = {0, 1, 2, 100}  # for shares, percentages and averages of two

FUNCTIONS = set("""
    + - * / // % || ~~ !~~ ~~* !~~* like_escape ilike_escape contains starts_with
    sum avg min max count count_star median quantile_cont stddev_samp arg_min arg_max first last any_value bool_or bool_and
    row_number rank dense_rank lag lead first_value last_value ntile
    round abs ceil floor least greatest lower upper trim concat ln exp sqrt
    date_trunc date_part year quarter month week day strftime date_diff to_years to_months to_weeks to_days trunc
""".split())  # fmt: skip

PARTS = set("""
    SELECT_NODE SET_OPERATION_NODE CTE_NODE BASE_TABLE SUBQUERY JOIN EMPTY
    ORDER_MODIFIER LIMIT_MODIFIER DISTINCT_MODIFIER ORDER_DEFAULT ASCENDING DESCENDING
    COLUMN_REF STAR FUNCTION VALUE_CONSTANT CASE_EXPR OPERATOR_CAST
    COMPARE_EQUAL COMPARE_NOTEQUAL COMPARE_LESSTHAN COMPARE_GREATERTHAN COMPARE_LESSTHANOREQUALTO
    COMPARE_GREATERTHANOREQUALTO COMPARE_BETWEEN COMPARE_IN COMPARE_NOT_IN COMPARE_DISTINCT_FROM COMPARE_NOT_DISTINCT_FROM
    CONJUNCTION_AND CONJUNCTION_OR OPERATOR_NOT OPERATOR_IS_NULL OPERATOR_IS_NOT_NULL OPERATOR_COALESCE OPERATOR_NULLIF
    WINDOW_AGGREGATE WINDOW_ROW_NUMBER WINDOW_RANK WINDOW_RANK_DENSE WINDOW_LAG WINDOW_LEAD WINDOW_FIRST_VALUE
    WINDOW_LAST_VALUE WINDOW_NTILE
""".split())  # fmt: skip

# Small numbers written as words, so "tiga ayam" or "three chickens" allows a 3
WORDS = {word: number for number, words in enumerate(
    ["three tiga", "four empat", "five lima", "six enam", "seven tujuh", "eight lapan", "nine sembilan",
     "ten sepuluh", "eleven sebelas", "twelve dozen dozen's sedozen"], start=3) for word in words.split()}  # fmt: skip


class Refused(ValueError):
    """The query broke a rule and was not run."""


def numbers_in(question: str) -> set[float]:
    found = {float(number) for number in re.findall(r"\d+(?:\.\d+)?", question)}
    return found | {float(WORDS[word]) for word in re.findall(r"[a-z']+", question.lower()) if word in WORDS}


def walk(part):
    """Every dictionary inside the tree."""
    if isinstance(part, dict):
        yield part
        for value in part.values():
            yield from walk(value)
    elif isinstance(part, list):
        for value in part:
            yield from walk(value)


def has_column(part) -> bool:
    return any(inner.get("type") == "COLUMN_REF" for inner in walk(part))


def shown(part, is_quantity: bool = False):
    """Only the parts whose VALUE can end up on the screen. Conditions and formats are skipped.

    Also says whether the part is being multiplied by a column, as a quantity would be.
    """
    if isinstance(part, list):
        for value in part:
            yield from shown(value, is_quantity)
    if not isinstance(part, dict) or part.get("class") in ("COMPARISON", "CONJUNCTION", "BETWEEN"):
        return
    yield part, is_quantity
    if part.get("type") == "CASE_EXPR":
        for check in part["case_checks"]:
            yield from shown(check["then_expr"], is_quantity)
        yield from shown(part["else_expr"], is_quantity)
        return
    children, name = part.get("children", []), part.get("function_name")
    if name == "*":
        yield from shown(children[0], has_column(children[1]))
        yield from shown(children[1], has_column(children[0]))
        return
    if name in ("round", "quantile_cont", "strftime", "lag", "lead", "ntile"):
        children = children[:1]  # the rest are settings, such as "2 decimals"
    elif name in ("date_trunc", "date_part", "date_diff"):
        children = children[1:]
    yield from shown(children, is_quantity and name not in ("+", "-"))
    if part.get("class") == "CAST":
        yield from shown(part["child"], is_quantity)
    for replaced in part.get("replace_list", []):
        yield from shown(replaced.get("value"))


def check_select_list(select: dict, quantities: set[float]) -> None:
    """Rule 3: what is shown must come from the data."""
    if select["from_table"]["type"] == "EMPTY":
        raise Refused("every SELECT must read from an approved table")
    for column in select["select_list"]:
        parts = list(shown(column))
        from_data = any(p.get("type") in ("COLUMN_REF", "STAR") or p.get("function_name") == "count_star"
                        or p.get("class") in ("SUBQUERY", "WINDOW") for p, _ in parts)  # fmt: skip
        if not from_data:
            raise Refused("every column shown must come from a table")
        for part, is_quantity in parts:
            if part.get("type") != "VALUE_CONSTANT" or part["value"]["is_null"]:
                continue
            value = part["value"]["value"]
            if part["value"]["type"]["id"] == "DECIMAL":
                value = decimal_value(part["value"])
            if isinstance(value, bool):
                continue
            if isinstance(value, str):
                if any(c.isdigit() for c in value):
                    raise Refused("text with numbers cannot be typed into the answer")
            elif not isinstance(value, (int, float)):
                raise Refused("this kind of typed-in value is not allowed")
            elif abs(value) not in PLAIN_NUMBERS | (quantities if is_quantity else set()):
                raise Refused(f"the number {value} is not from the data, or a quantity from the question")
    for part in walk(select["select_list"]):
        if any(c.isdigit() for c in part.get("alias") or ""):
            raise Refused("column names cannot contain numbers")


def decimal_value(value: dict) -> float:
    """DuckDB stores 0.5 as the whole number 5 with 1 decimal place."""
    scale = value["type"]["type_info"]["scale"]
    return float(value["value"]) / 10**scale


def check(con: duckdb.DuckDBPyConnection, sql: str, question: str = "") -> None:
    """Raise Refused unless the query follows every rule. Nothing is run here."""
    if len(sql) > MAX_SQL_LENGTH:
        raise Refused("the query is too long")
    try:
        statements = con.extract_statements(sql)
    except duckdb.Error as error:
        raise Refused(f"this is not valid SQL: {str(error).splitlines()[0]}") from None
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise Refused("only one SELECT query is allowed")
    tree = json.loads(con.execute("SELECT json_serialize_sql(?::VARCHAR)", [sql]).fetchone()[0])
    if tree["error"]:
        raise Refused("only SELECT queries are allowed")

    parts = list(walk(tree["statements"]))
    own_names = {entry["key"].lower() for part in parts if isinstance(part.get("map"), list) for entry in part["map"]}
    own_names |= {part["cte_name"].lower() for part in parts if part.get("cte_name")}
    if own_names & set(TABLES):
        raise Refused("a WITH name cannot copy a table's name")
    for part in parts:
        kind = part.get("type")
        if isinstance(kind, str) and kind not in PARTS and not kind.endswith("_TYPE_INFO"):
            raise Refused(f"{kind.lower().replace('_', ' ')} is not allowed")
        if "table_name" in part and kind == "BASE_TABLE":
            name = part["table_name"].lower()
            if part["schema_name"] or part["catalog_name"] or name not in TABLES.keys() | own_names:
                raise Refused(f"the table {part['table_name']} is not approved")
        if part.get("function_name") and part["function_name"].lower() not in FUNCTIONS:
            raise Refused(f"the function {part['function_name']} is not allowed")
        if part.get("sample"):
            raise Refused("random samples are not allowed")
    quantities = numbers_in(question)
    for part in parts:
        if part.get("type") == "SELECT_NODE":
            check_select_list(part, quantities)


def run(con: duckdb.DuckDBPyConnection, sql: str, question: str = "",
        seconds: float = MAX_SECONDS) -> tuple[pd.DataFrame, bool]:  # fmt: skip
    """Check the query, then run it with limits. Also says whether rows were cut off."""
    check(con, sql, question)
    cursor = con.cursor()
    timer = threading.Timer(seconds, cursor.interrupt)
    timer.start()
    try:
        query = sql.strip().rstrip(";")
        table = cursor.execute(f"SELECT * FROM (\n{query}\n) LIMIT {MAX_ROWS + 1}").df()
    except duckdb.InterruptException:
        raise Refused("the query took too long and was stopped") from None
    finally:
        timer.cancel()
        cursor.close()
    return table.head(MAX_ROWS), len(table) > MAX_ROWS
