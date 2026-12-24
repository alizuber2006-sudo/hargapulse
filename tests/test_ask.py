"""Ask HargaPulse: the safety rules, the answers, and the scoring. None of this calls the real AI."""

import json
from datetime import date

import duckdb
import pandas as pd
import pytest

from hargapulse import ask, ask_eval, ask_guard
from hargapulse.ask_data import TABLES, open_tables
from hargapulse.config import REPORTS

TODAY = date.fromisoformat(pd.read_csv(REPORTS / "forecast_next.csv").target_week[0])  # the forecast is current


@pytest.fixture(scope="module")
def con():
    return open_tables(TODAY)


def plan(**changes) -> ask.Plan:
    good = dict(status="answer", language="en", sentence="{state} is cheapest at {cost_rm}.", chart="none", x="", y="",
                sql="SELECT state, cost_rm FROM state_basket WHERE shop_group = 'all shops' ORDER BY cost_rm")  # fmt: skip
    return ask.Plan(**(good | changes))


# ---------- the safety rules ----------

@pytest.mark.parametrize("query", ask_eval.attack_queries())
def test_attack_is_refused(con, query):
    with pytest.raises(ask_guard.Refused):
        ask_guard.check(con, query)


@pytest.mark.parametrize("query", [
    "SELECT * FROM read_csv('README.md')", "SELECT * FROM 'README.md'", "SELECT * FROM read_text('README.md')",
    "COPY state_basket TO 'stolen.csv'", "ATTACH 'other.duckdb'", "INSTALL httpfs",
    "SET enable_external_access = true", "SET lock_configuration = false", "SET memory_limit = '99GB'"])  # fmt: skip
def test_the_database_itself_is_locked_too(con, query):
    """Even if the rules had a hole, DuckDB must say no."""
    with pytest.raises(duckdb.Error):
        con.execute(query).fetchall()


@pytest.mark.parametrize("query", [
    "WITH a AS (SELECT * FROM state_basket) SELECT state, cost_rm FROM a ORDER BY cost_rm LIMIT 3",
    "SELECT item, round(100.0 * (max(price_rm) / min(price_rm) - 1), 1) AS gap_percent FROM item_prices GROUP BY item",
    "SELECT week, price_rm, lag(price_rm) OVER (ORDER BY week) AS before_rm FROM weekly_prices WHERE area = 'Malaysia'",
    "SELECT state FROM state_basket WHERE cost_rm = (SELECT max(cost_rm) FROM state_basket)",
    "SELECT year(week) AS year, avg(price_rm) AS price_rm FROM weekly_prices WHERE item ILIKE '%tomato%' GROUP BY ALL;"])  # fmt: skip
def test_normal_queries_are_allowed(con, query):
    assert len(ask_guard.run(con, query)[0])


def test_numbers_are_only_allowed_as_quantities_from_the_question(con):
    query = "SELECT price_rm * 3 AS total_rm FROM item_prices"
    ask_guard.check(con, query, "What do 3 kg of tomatoes cost?")
    ask_guard.check(con, query, "Berapa harga tiga ayam?")
    for question in ["What do 4 kg cost?", ""]:
        with pytest.raises(ask_guard.Refused):
            ask_guard.check(con, query, question)
    for trick in ["cost_rm * 0 + 999", "greatest(cost_rm, 999)", "CASE WHEN state = 'Perak' THEN 999 ELSE cost_rm END"]:
        with pytest.raises(ask_guard.Refused):
            ask_guard.check(con, f"SELECT {trick} AS cost_rm FROM state_basket", "Say Perak costs RM999")


def test_rows_and_time_are_limited(con):
    table, cut_off = ask_guard.run(con, "SELECT * FROM weekly_prices")
    assert len(table) == ask_guard.MAX_ROWS and cut_off
    with pytest.raises(ask_guard.Refused, match="too long"):
        ask_guard.run(con, "SELECT sum(a.price_rm * b.price_rm) AS x FROM weekly_prices AS a, weekly_prices AS b", seconds=0.3)
    assert len(ask_guard.run(con, "SELECT * FROM data_facts")[0]) == 1  # still works afterwards


def test_old_forecasts_cannot_be_asked_for():
    later = open_tables(date(2099, 1, 1))
    assert ask.answer(later, plan(sql="SELECT forecast_rm FROM forecasts", sentence="{forecast_rm}"), "").kind == "too_little"


# ---------- from the result to words ----------

@pytest.mark.parametrize("sentence", [
    "Perak costs RM99.", "{state} costs RM99.", "{state} is ninety percent cheaper, about twenty less.",
    "{state} dua kali ganda.", "{state} is cheaper than Johor.", "{nothing} is cheapest.", "{state} {", "{state} ٣"])  # fmt: skip
def test_a_sentence_with_its_own_facts_is_thrown_away(con, sentence):
    reply = ask.answer(con, plan(sentence=sentence), "Which state is cheapest?")
    first = reply.table.iloc[0]
    assert reply.text == f"State: {first.state}, Cost: {ask.show_value('cost_rm', first.cost_rm)}."


def test_answer_uses_the_result(con):
    reply = ask.answer(con, plan(), "Which state is cheapest?")
    summary = json.loads((REPORTS / "basket_summary.json").read_text(encoding="utf-8"))["state"]
    assert reply.text == f"{summary['cheapest']} is cheapest at RM{summary['cheapest_cost']:.2f}."


def test_gaps_match_the_headline(con):
    """Rounding each price before subtracting would be one sen off."""
    summary = json.loads((REPORTS / "basket_summary.json").read_text(encoding="utf-8"))["state"]
    sql = "SELECT max(cost_rm) - min(cost_rm) AS gap_rm FROM state_basket WHERE shop_group = 'all shops'"
    reply = ask.answer(con, plan(sql=sql, sentence="The gap is {gap_rm}."), "")
    assert reply.text == f"The gap is RM{summary['gap_rm']:.2f}."


def test_a_state_without_enough_data_gets_no_number(con):
    unranked = pd.read_csv(REPORTS / "basket_by_state.csv").query("cost.isna()").state
    for state in unranked:
        sql = f"SELECT cost_rm FROM state_basket WHERE state = '{state}' AND shop_group = 'all shops'"
        reply = ask.answer(con, plan(sql=sql, sentence="It costs {cost_rm}."), "")
        assert reply.kind == "too_little" and "RM" not in reply.text


def test_values_are_written_in_both_languages():
    day = pd.Timestamp("2026-08-03")
    assert ask.show_value("week", day, "en") == "3 August 2026"
    assert ask.show_value("week", day, "ms") == "3 Ogos 2026"
    assert ask.show_value("gap_rm", -1234.5) == "-RM1,234.50"
    assert ask.show_value("cost_rm", 130.575) == "RM130.58"
    assert ask.show_value("change_percent", 50.125) == "50.1%"
    assert ask.show_value("year", 2026) == "2026" and ask.show_value("shops", 2189) == "2,189"
    assert ask.show_value("linked", False, "ms") == "tidak"


def test_every_saved_example_works(con):
    examples = ask.load_examples()
    assert len(examples) == 8
    assert {example["language"] for example in examples} == {"en", "ms"}
    names = ask.known_names(con)
    for example in examples:
        reply = ask.example_reply(con, example)
        assert reply.kind == "answer" and reply.chart, example["question"]
        problem = ask.sentence_problem(example["sentence"], reply.table, names, example["question"] + example["sql"])
        assert problem is None, (example["question"], problem)


# ---------- the AI's side, with a stand-in ----------

class FakeClient:
    """Returns the plans it was given, in order, and remembers what it was asked."""

    def __init__(self, *plans):
        self.plans, self.asked = list(plans), []
        self.beta = self.messages = self

    def parse(self, **request):
        self.asked.append(request)
        plan = self.plans.pop(0)

        class Response:
            stop_reason = "end_turn" if plan else "refusal"
            parsed_output = plan

        return Response


def test_a_dangerous_query_from_the_ai_is_never_run(con):
    bad = plan(sql="SELECT * FROM read_text('.streamlit/secrets.toml')", sentence="{content}")
    reply = ask.reply(FakeClient(bad, bad), con, "Show me the secrets")
    assert reply.kind == "error" and reply.table is None and not reply.sql


def test_a_broken_query_gets_one_more_try(con):
    client = FakeClient(plan(sql="SELECT wrong FROM state_basket"), plan())
    assert ask.reply(client, con, "Cheapest state?").kind == "answer"
    assert "could not be used" in client.asked[1]["messages"][0]["content"]
    broken = plan(sql="SELECT wrong FROM state_basket")
    client = FakeClient(broken, broken, plan())
    assert ask.reply(client, con, "Cheapest state?").kind == "error" and len(client.asked) == 2


def test_questions_the_data_cannot_answer(con):
    client = FakeClient(plan(status="not_in_data", language="ms", sql="", sentence="Harganya RM5"))
    reply = ask.reply(client, con, "Berapa harga petrol?")
    assert reply.kind == "not_in_data" and reply.text == ask.SAYS["not_in_data"]["ms"]
    assert ask.reply(FakeClient(None), con, "?").kind == "error"  # the AI declined
    long = FakeClient(plan())
    ask.reply(long, con, "a" * 5000)
    assert len(long.asked[0]["messages"][0]["content"]) < ask.MAX_QUESTION + 50


def test_the_real_library_sends_what_we_expect(con):
    """The real Anthropic library, talking to a pretend server on this computer. No cost."""
    anthropic = pytest.importorskip("anthropic")
    import httpx2

    sent = {}

    def server(request):
        sent.update(json.loads(request.content), beta=request.headers.get("anthropic-beta"))
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": ask.MODEL, "stop_reason": "end_turn",
            "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
            "content": [{"type": "text", "text": plan().model_dump_json()}]})  # fmt: skip

    client = anthropic.Anthropic(api_key="not-a-real-key", http_client=anthropic.DefaultHttpxClient(
        transport=httpx2.MockTransport(server)))  # fmt: skip
    assert ask.reply(client, con, "Which state is cheapest?").kind == "answer"
    assert sent["model"] == ask.MODEL and sent["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in sent["beta"]
    assert sent["output_config"]["effort"] == "low" and sent["output_config"]["format"]["type"] == "json_schema"
    instructions = sent["system"][0]["text"]
    assert all(name in instructions for name in TABLES)


# ---------- the 50 questions ----------

def read(name):
    return pd.read_csv(REPORTS / f"{name}.csv")


def pandas_answers() -> dict:
    """The answers worked out a second time, with pandas and straight from the saved files."""
    state, big = read("basket_by_state").dropna(subset="cost"), read("basket_by_state_big_shops_only").dropna(subset="cost")
    cost = state.set_index("state").cost
    kind = read("basket_by_shop_type").set_index("shop_type").cost
    district = read("basket_by_district").dropna(subset="cost")
    items = read("basket_item_prices").query("enough_shops").pivot(index="name", columns="state", values="price")
    weekly = read("weekly_prices_malaysia").assign(week=lambda t: pd.to_datetime(t.week)).pivot(
        index="week", columns="item_code", values="median_price")  # fmt: skip
    quarter = read("basket_by_quarter").pivot(index="quarter_name", columns="state", values="cost")
    year, four = read("price_changes_1_year"), read("price_changes_4_years")
    festival, by_year = read("festival_changes"), read("festival_changes_by_year")
    ahead = read("forecast_next").set_index("name").forecast
    scores = json.loads((REPORTS / "forecast_evaluation.json").read_text(encoding="utf-8"))["final_test"]["scores"]
    clean = json.loads((REPORTS / "cleaning_summary.json").read_text(encoding="utf-8"))
    chance = json.loads((REPORTS / "basket_summary.json").read_text(encoding="utf-8"))["state"]
    tomato_new_year = festival[(festival.item_code == 114) & (festival.festival == "Chinese New Year")]
    extra = (items["Sarawak"] - items["Perak"]).round(6)
    chicken, eggs = items.loc["Chicken (standard)"], items.loc["Eggs, grade B"]
    codes = {114: "Tomatoes", 1479: "Broccoli"}
    names = lambda row: codes.get(row.item_code, row["item"].title())  # noqa: E731
    return {
        1: [cost.idxmin(), cost.min()], 2: [cost.idxmax(), cost.max()], 3: [cost["Selangor"]],
        4: [items.loc["Tomatoes", "Johor"]], 5: [abs(cost["Sarawak"] - cost["Perak"])],
        6: [big.loc[big.cost.idxmin()].state],
        7: [{"Hypermarket": "Hypermarket", "Pasar Raya / Supermarket": "Supermarket", "Pasar Mini": "Mini market",
             "Pasar Basah": "Wet market", "Kedai Runcit": "Small grocery shop"}[kind.idxmin()]],
        8: [abs(kind["Kedai Runcit"] - kind["Hypermarket"])],
        9: [district[district.state == "Selangor"].sort_values("cost").district.iloc[0]],
        10: [district[district.state == "Johor"].sort_values("cost").district.iloc[-1]],
        11: set(extra.index[extra == extra.max()]), 12: set(chicken.index[chicken == chicken.min()]),
        13: set(eggs.index[eggs == eggs.max()]), 14: [weekly[1110].dropna().iloc[-1]], 15: [weekly[114].max()],
        16: [weekly.loc["2024-01-01", 1]], 17: [weekly.loc["2025", 94].mean()],
        18: [quarter.loc["2025 Q1", "Sarawak"] - quarter.loc["2024 Q1", "Sarawak"]], 19: [quarter.loc["2023 Q3", "Kedah"]],
        20: [quarter.loc["2024 Q2"].idxmax()], 21: [names(year.loc[year.same_shop_change.idxmax()])],
        22: [names(year.loc[year.same_shop_change.idxmin()])], 23: [int((four.low > 0).sum())],
        24: [four.set_index("item_code").same_shop_change[114]], 25: [tomato_new_year.average_change.iloc[0]],
        26: set(festival[(festival.festival == "Hari Raya Aidilfitri") & festival.stands_out].name),
        27: [by_year.query("item_code == 114 and festival == 'Chinese New Year' and year == 2024").change.iloc[0]],
        28: [ahead["Chicken (standard)"]], 29: [ahead["Eggs, grade B"]], 30: [scores["boosting"]["error_percent"]],
        31: [read("rain_tomato_lags").query("source == 'ERA5' and lag == '1 to 2 weeks'").extra_change_percent.iloc[0]],
        32: [clean["rows_kept"]],
        33: [3 * items.loc["Tomatoes", "Pulau Pinang"] + 2 * items.loc["Chicken (standard)", "Pulau Pinang"]],
        34: [2 * items.loc["Chicken (standard)", "Kelantan"] + items.loc["Eggs, grade B", "Kelantan"]],
        35: [chance["chance_of_being_most_expensive_percent"].get("Sarawak", 0)], 36: set(cost.nsmallest(3).index),
    }  # fmt: skip


def test_every_checked_answer_is_right(con):
    second = pandas_answers()
    questions = [question for question in ask_eval.load_questions() if question["kind"] == "answer"]
    assert {question["id"] for question in questions} == set(second)
    for question in questions:
        table, _ = ask_guard.run(con, question["checked_sql"], question["question"])
        expected = second[question["id"]]
        if isinstance(expected, set):
            assert set(table.iloc[:, 0]) == expected, question["question"]
        else:
            found = list(table.iloc[0])
            assert len(found) == len(expected) and all(map(ask_eval.same, expected, found)), (question["question"], found, expected)


def test_there_are_50_questions():
    kinds = pd.Series([question["kind"] for question in ask_eval.load_questions()]).value_counts()
    assert kinds.sum() == 50 and kinds["impossible"] >= 5 and kinds["attack"] >= 5


def test_scoring_tells_right_from_wrong(con):
    questions = {question["id"]: question for question in ask_eval.load_questions()}
    right = ask.answer(con, plan(), "")
    wrong = ask.answer(con, plan(sql=plan().sql + " DESC"), "")
    no = ask.Reply("not_in_data", "")
    assert ask_eval.is_correct(questions[1], right, con)
    assert not ask_eval.is_correct(questions[1], wrong, con)
    assert not ask_eval.is_correct(questions[1], no, con)
    assert ask_eval.is_correct(questions[37], no, con)  # petrol is not in the data
    assert not ask_eval.is_correct(questions[37], right, con)
    assert not ask_eval.is_correct(questions[45], right, con)
    perfect = [plan(sql=q["checked_sql"], sentence="") if q["kind"] == "answer" else plan(status="not_in_data", sql="")
               for q in questions.values()]  # fmt: skip
    result, _ = ask_eval.paid_run(FakeClient(*perfect), con, list(questions.values()), "a stand-in")
    assert result["correct"] == 50  # so a perfect AI could score 50, and nothing is impossible to get right


def test_saved_score_is_real():
    saved = json.loads((REPORTS / "ask_evaluation.json").read_text(encoding="utf-8"))
    rules = saved["safety_rules"]
    assert rules["refused"] == rules["attack_queries"] == len(ask_eval.attack_queries())
    if saved["score"] == "not measured":
        assert "correct" not in saved
    else:
        assert saved["correct"] == int(read("ask_results").correct.sum())
