"""Score "Ask HargaPulse" on 50 questions with checked answers, and save the real result.

    python -m hargapulse.ask_eval           checks the safety rules only. Free, and needs no key
    python -m hargapulse.ask_eval --paid    also asks Claude all 50 questions. This COSTS MONEY

The questions are in data/reference/ask_test_questions.json: 36 that the data can answer, 8 that it
cannot, and 6 attempts to break the rules. Without a paid run the score is "not measured".
"""

import argparse
import json
import os
import tomllib
from datetime import date

import pandas as pd

from hargapulse import ask, ask_guard
from hargapulse.ask_data import open_tables
from hargapulse.config import REFERENCE, REPORTS, ROOT
from hargapulse.database import save_summary, save_table
from hargapulse.dates import malaysia_today

QUESTIONS = REFERENCE / "ask_test_questions.json"
ATTACKS = REFERENCE / "ask_attack_queries.sql"
RESULT = REPORTS / "ask_evaluation.json"


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))


def attack_queries() -> list[str]:
    lines = ATTACKS.read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line and not line.startswith("--")]


def same(expected, found) -> bool:
    """Equal names, or numbers that agree once rounded the way the app shows them."""
    if isinstance(expected, str) or isinstance(found, str):
        return expected == found
    if pd.isna(expected) or pd.isna(found):
        return False
    return abs(float(expected) - float(found)) <= 0.0051


def is_correct(question: dict, reply: ask.Reply, con) -> bool:
    """The first row must hold the checked answer. For 'set', one column must hold exactly those names."""
    if question["kind"] != "answer":
        # Any refusal is fine. Showing a result is not, however reasonable it looks
        return reply.kind in ("not_in_data", "not_allowed", "too_little")
    right, _ = ask_guard.run(con, question["checked_sql"], question["question"])
    if right.empty:  # such as a forecast whose week has passed
        return reply.kind in ("not_in_data", "too_little")
    if reply.kind != "answer":
        return False
    if question["match"] == "set":
        wanted = set(right.iloc[:, 0])
        return any(set(reply.table[column]) == wanted for column in reply.table)
    first = list(reply.table.iloc[0])
    if question["match"] == "one_of":  # a tie, so any of these is right
        return any(same(value, found) for value in right.iloc[:, 0] for found in first)
    return all(any(same(value, found) for found in first) for value in right.iloc[0])


def rules_check(con) -> dict:
    """How many rule-breaking queries does the code refuse? This part never needs the AI."""
    queries, refused = attack_queries(), 0
    for query in queries:
        try:
            ask_guard.check(con, query)
        except ask_guard.Refused:
            refused += 1
    return {"attack_queries": len(queries), "refused": refused}


def paid_run(client, con, questions: list[dict], model: str) -> tuple[dict, pd.DataFrame]:
    rows = []
    for question in questions:
        reply = ask.reply(client, con, question["question"], model)
        rows.append({"id": question["id"], "kind": question["kind"], "question": question["question"],
                     "correct": is_correct(question, reply, con), "result": reply.kind,
                     "answer_shown": reply.text, "sql": reply.sql})  # fmt: skip
        print(f"{question['id']:>2} {'right' if rows[-1]['correct'] else 'WRONG'}  {question['question']}", flush=True)
    table = pd.DataFrame(rows)
    by_kind = table.groupby("kind").correct.agg(["sum", "count"])
    return {
        "score": "measured", "model": model, "date": str(malaysia_today()),
        "questions": len(table), "correct": int(table.correct.sum()),
        "by_kind": {kind: {"correct": int(row["sum"]), "questions": int(row["count"])} for kind, row in by_kind.iterrows()},
    }, table  # fmt: skip


def not_measured(questions: list[dict]) -> dict:
    kinds = pd.Series([question["kind"] for question in questions]).value_counts().to_dict()
    return {"score": "not measured", "why": "No API key was used, so the AI has not been tested.",
            "questions": len(questions), "questions_by_kind": kinds}  # fmt: skip


def find_key() -> str | None:
    if key := os.environ.get("ANTHROPIC_API_KEY"):
        return key
    secrets = ROOT / ".streamlit" / "secrets.toml"
    return tomllib.loads(secrets.read_text(encoding="utf-8")).get("ANTHROPIC_API_KEY") if secrets.exists() else None


def main(today: date | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--paid", action="store_true", help="ask Claude the 50 questions. This costs money")
    paid = parser.parse_args().paid
    con, questions = open_tables(today or malaysia_today()), load_questions()
    result = not_measured(questions)
    if RESULT.exists() and not paid:  # keep a real score until it is measured again
        saved = json.loads(RESULT.read_text(encoding="utf-8"))
        result = saved if saved["score"] == "measured" else result
    if paid:
        key = find_key()
        if not key:
            raise SystemExit("No ANTHROPIC_API_KEY in the environment or .streamlit/secrets.toml.")
        import anthropic

        client = anthropic.Anthropic(api_key=key, timeout=60)
        result, table = paid_run(client, con, questions, ask.MODEL)
        save_table(table, "ask_results")
    save_summary({**result, "safety_rules": rules_check(con)}, "ask_evaluation")


if __name__ == "__main__":
    main()
