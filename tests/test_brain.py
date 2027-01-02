"""The AI part, with a pretend Gemini. No key and no internet needed."""

import json
import socket
from types import SimpleNamespace

import pytest

from works_on_my_phone.brain import gemini as gemini_file
from works_on_my_phone.brain.choosers import AIChooser, Situation
from works_on_my_phone.brain.gemini import Blocked, Gemini, OutOfFreeCalls
from works_on_my_phone.brain.judge import Judge
from works_on_my_phone.brain.limits import MinuteLimit
from works_on_my_phone.brain.planner import make_plan
from works_on_my_phone.brain.saved import SavedAnswers
from works_on_my_phone.crash.log import Crash
from works_on_my_phone.phone.screen import Screen


class Problem(Exception):
    def __init__(self, status_code: int, text: str = "try later"):
        super().__init__(text)
        self.status_code = status_code


class FakeClient:
    """Answers every question. Raises the given problems first."""

    def __init__(self, *problems: Exception, plan: dict | None = None):
        self.problems, self.plan, self.requests = list(problems), plan, []
        self.decisions = SimpleNamespace(create=self._decide)
        self.interactions = SimpleNamespace(create=self._write)

    def _decide(self, **request):
        self.requests.append(request)
        if self.problems:
            raise self.problems.pop(0)
        return SimpleNamespace(answers={name: self._answer(q) for name, q in request["questions"].items()})

    def _answer(self, question: dict):
        if question["type"] == "noul":
            return SimpleNamespace(type="noul", noul=0.9)
        keys = list(question["criteria"])
        return SimpleNamespace(type="choice", probabilities={key: 1 / len(keys) for key in keys})

    def _write(self, **request):
        self.requests.append(request)
        return SimpleNamespace(output_text=json.dumps(self.plan))


def gemini(folder, client, try_number=1) -> Gemini:
    made = Gemini(SavedAnswers(folder, try_number), client=client)
    for limit in made.limits.values():
        limit._sleep = lambda seconds: None
    return made


QUESTION = {"done": {"type": "noul", "instructions": "Is it done?"}}


def test_the_same_question_is_asked_only_once(tmp_path):
    client = FakeClient()
    assert gemini(tmp_path, client).decide("x", QUESTION) == gemini(tmp_path, client).decide("x", QUESTION)
    assert len(client.requests) == 1


def test_a_second_try_gets_its_own_answers(tmp_path):
    client = FakeClient()
    gemini(tmp_path, client, 1).decide("x", QUESTION)
    gemini(tmp_path, client, 2).decide("x", QUESTION)
    assert len(client.requests) == 2


def test_waits_and_tries_again_when_google_is_busy(tmp_path):
    ai = gemini(tmp_path, FakeClient(Problem(503), Problem(429)))
    assert ai.decide("x", QUESTION) == {"done": 0.9}
    assert ai.waited == 20


def test_asks_again_when_google_never_answers(tmp_path, monkeypatch):
    """The real client, and a server that takes the call and stays silent. Without a limit this waits forever."""
    with socket.create_server(("127.0.0.1", 0)) as silent:
        monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{silent.getsockname()[1]}")
        monkeypatch.setenv("GEMINI_API_KEY", "not a real key")
        monkeypatch.setattr(gemini_file, "ANSWER_TIME", 0.2)
        ai = gemini(tmp_path, client=None)
        with pytest.raises(Exception, match="timed out"):
            ai.decide("x", QUESTION)
    assert ai.waited == sum(gemini_file.WAITS)


def test_stops_when_the_free_calls_of_the_day_are_used_up(tmp_path):
    client = FakeClient(Problem(429, "Quota exceeded: requests per day"))
    with pytest.raises(OutOfFreeCalls):
        gemini(tmp_path, client).decide("x", QUESTION)
    assert len(client.requests) == 1


def test_a_refused_text_is_reported_as_blocked(tmp_path):
    with pytest.raises(Blocked):
        gemini(tmp_path, FakeClient(Problem(400, "Request blocked due to safety"))).decide("x", QUESTION)


def test_other_mistakes_are_not_hidden(tmp_path):
    with pytest.raises(Problem):
        gemini(tmp_path, FakeClient(Problem(401, "wrong key"))).decide("x", QUESTION)


def test_the_limit_waits_until_the_last_minute_has_room():
    now = [0.0]
    limit = MinuteLimit(2, 1000, clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    limit.wait_for(100)
    limit.wait_for(100)
    assert limit.waited == 0
    limit.wait_for(100)  # a third call in the same minute
    assert limit.waited == 60
    limit.wait_for(950)  # too many tokens together with the last one
    assert limit.waited == 120


def test_one_call_carries_all_three_questions(tmp_path):
    client = FakeClient()
    screen = Screen("com.example", ".Main", (), ("Notes",), (720, 1280))
    situation = Situation("It crashes", ("Open settings", "Tap export"), 0, (), screen, ("Tap A", "Tap B"))
    choice = AIChooser(gemini(tmp_path, client)).choose(situation)
    assert len(client.requests) == 1
    assert choice.step_done == 0.9
    assert len(choice.now) == len(choice.after) == 2  # "other" is not an action
    assert "Tap export" in client.requests[0]["questions"]["after"]["instructions"]


def test_a_plan_has_steps_and_texts(tmp_path):
    answer = {
        "needs": "nothing",
        "question": "Which screen?",
        "ideas": [{"steps": ["Open search", "Type com"], "texts": ["com"]}, {"steps": ["Open menu"], "texts": []}],
    }
    plan = make_plan(gemini(tmp_path, FakeClient(plan=answer)), "Crash", "when I search com")
    assert plan.ideas[0].steps == ("Open search", "Type com")
    assert plan.ideas[0].texts == ("com",)
    assert plan.ideas[1].texts == ("test",)


def test_exact_texts_are_copied_by_code_because_the_ai_translates_them(tmp_path):
    answer = {"needs": "nothing", "question": "", "ideas": [{"steps": ["Type a backslash"], "texts": ["\\"]}]}
    report = "``A very long crash name`` after I tap `New card`, tap `Front` and type `&bsol;` there"
    plan = make_plan(gemini(tmp_path, FakeClient(plan=answer)), "Crash", report)
    assert plan.ideas[0].texts == ("\\", "&bsol;")


def test_a_report_with_a_crash_record_needs_no_ai_to_judge(tmp_path):
    client = FakeClient()
    record = "java.lang.NullPointerException: x\n  at com.example.Notes.save(Notes.java:1)"
    judge = Judge(gemini(tmp_path, client), "java.io.IOException: only a warning\n  at com.a.B.c(B.java:1)\n" + record)
    assert judge.fits(Crash("java.lang.NullPointerException", "", ("com.example.Notes.save",), ""))
    assert client.requests == []
    judge.fits(Crash("java.lang.NullPointerException", "", ("com.example.Other.run",), ""))
    assert len(client.requests) == 1  # another crash, so the AI decides
