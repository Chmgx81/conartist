"""End-to-end tests against a real HTTP server.

These exist because the browser is the product here. They check the two things
that would be embarrassing to get wrong: the answer key never reaches the
browser, and the server survives the threaded request pattern it actually runs.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from conartist import app, coach


@pytest.fixture(scope="module")
def base_url(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("db")
    monkey = pytest.MonkeyPatch()
    monkey.setenv("CONARTIST_DB", str(tmp / "http.db"))
    # These tests cover the HTTP contract, so the optional model must not make
    # a network call inside them. The coach has its own tests.
    monkey.setattr(coach.model, "complete", lambda *a, **k: None)
    # A drill the agent would write for this person never arrives in a test:
    # the model is not there, and no request may wait to find out.
    monkey.setattr(coach.model, "available", lambda: False)
    server = app.make_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    yield f"http://{host}:{port}"
    server.shutdown()
    server.server_close()
    monkey.undo()


@pytest.fixture(autouse=True)
def fresh_coach_memo():
    """The coach remembers what it already explained, so a test that counts
    model calls must start from an empty memo."""
    coach._MEMO.clear()
    yield


def _post(url: str, payload: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read())


def _get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read())


def test_health_endpoint_answers(base_url):
    assert _get(f"{base_url}/healthz")["ok"] is True


def test_meta_matches_the_corpus(base_url):
    from conartist.corpus import ACTIONS, CATEGORY_LABELS

    meta = _get(f"{base_url}/api/meta")
    assert [a["id"] for a in meta["actions"]] == list(ACTIONS)
    assert [a["label"] for a in meta["actions"]] == list(ACTIONS.values())
    assert [c["id"] for c in meta["categories"]] == list(CATEGORY_LABELS)


def test_sample_is_a_real_drill_without_an_answer_key(base_url):
    from conartist.corpus import BY_KEY

    drill = _get(f"{base_url}/api/sample")["drill"]
    assert drill["key"] == "parcel-2"
    assert drill["body"] == BY_KEY["parcel-2"].body
    assert "flags" not in drill
    assert "safe_actions" not in drill


def test_drill_response_never_contains_the_answer_key(base_url):
    _post(f"{base_url}/api/profiles", {"profile": "Mum"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Mum"})["drill"]
    assert set(drill) == {
        "key",
        "category",
        "level",
        "sender",
        "handle",
        "channel",
        "body",
        "origin",
        "reason",
    }
    for secret in ("flags", "safe_actions", "is_scam"):
        assert secret not in drill


def test_harmful_answer_scores_zero_and_returns_the_key(base_url):
    _post(f"{base_url}/api/profiles", {"profile": "Mum"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Mum"})["drill"]
    result = _post(
        f"{base_url}/api/answer",
        {"profile": "Mum", "key": drill["key"], "action": "pay"},
    )
    assert result["verdict"]["score"] == 0
    assert result["verdict"]["flags"]


def test_answer_never_calls_the_model(base_url, monkeypatch):
    """The grade is code. If a model call creeps back into this route, the
    verdict goes back to waiting a second for an explanation nobody asked for.
    """

    def explode(*args, **kwargs):
        raise AssertionError("/api/answer reached the model")

    monkeypatch.setattr(coach.model, "complete", explode)
    _post(f"{base_url}/api/profiles", {"profile": "Speed"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Speed"})["drill"]
    result = _post(
        f"{base_url}/api/answer",
        {"profile": "Speed", "key": drill["key"], "action": "pay"},
    )
    assert result["verdict"]["score"] == 0


def test_coach_refuses_an_answer_that_was_never_given(base_url):
    _post(f"{base_url}/api/profiles", {"profile": "Stranger"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Stranger"})["drill"]
    with pytest.raises(urllib.error.HTTPError) as err:
        _post(
            f"{base_url}/api/coach",
            {"profile": "Stranger", "key": drill["key"], "action": "pay"},
        )
    assert err.value.code == 409


def test_coach_answers_once_the_answer_is_recorded(base_url, monkeypatch):
    monkeypatch.setattr(
        coach.model, "complete", lambda *a, **k: "The fee was the tell."
    )
    _post(f"{base_url}/api/profiles", {"profile": "Coach"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Coach"})["drill"]
    _post(
        f"{base_url}/api/answer",
        {"profile": "Coach", "key": drill["key"], "action": "pay"},
    )
    result = _post(
        f"{base_url}/api/coach",
        {"profile": "Coach", "key": drill["key"], "action": "pay"},
    )
    assert result["coach"] == "The fee was the tell."


def test_a_drill_carries_the_standing_and_the_stored_name(base_url):
    """Starting a person used to be three round trips to the proxy: create,
    fetch the scoreboard, fetch a drill. It is one now, so it must carry all
    three answers.
    """
    result = _post(f"{base_url}/api/drill", {"profile": "  Ada  "})
    assert result["profile"] == "Ada"
    assert result["drill"]["key"]
    assert result["stats"]["drills"] == 0

    _post(
        f"{base_url}/api/answer",
        {"profile": "Ada", "key": result["drill"]["key"], "action": "report"},
    )
    after = _post(f"{base_url}/api/drill", {"profile": "Ada"})
    assert after["stats"]["drills"] == 1
    assert after["stats"]["categories"]


def test_a_drill_waits_for_the_message_being_written(base_url, monkeypatch):
    """A miss promises a new message. If the next request lands while that
    message is still being written, it waits: handing back an unrelated drill
    is the promise quietly broken on camera and in front of the person.
    """
    gate = threading.Event()
    monkeypatch.setattr(app, "WRITE_WAIT", 2.0)
    with app._writing_lock:
        app._writing["Owed"] = gate

    def release():
        time.sleep(0.25)
        with app._writing_lock:
            app._writing.pop("Owed", None)
        gate.set()

    threading.Thread(target=release, daemon=True).start()
    started = time.monotonic()
    result = _post(f"{base_url}/api/drill", {"profile": "Owed", "await_write": True})
    assert time.monotonic() - started >= 0.25
    assert result["drill"]["key"]


def test_a_drill_does_not_wait_unless_the_browser_asks(base_url):
    """Only the screen that shows the promise waits. A first drill, a refresh,
    or the measurement script must never sit behind somebody's model call.
    """
    gate = threading.Event()
    with app._writing_lock:
        app._writing["Unasked"] = gate
    try:
        started = time.monotonic()
        result = _post(f"{base_url}/api/drill", {"profile": "Unasked"})
        assert time.monotonic() - started < 2.0
        assert result["drill"]["key"]
    finally:
        with app._writing_lock:
            app._writing.pop("Unasked", None)


def test_unknown_drill_is_rejected(base_url):
    with pytest.raises(urllib.error.HTTPError) as err:
        _post(
            f"{base_url}/api/answer", {"profile": "Mum", "key": "nope", "action": "pay"}
        )
    assert err.value.code == 400


def test_bad_profile_name_is_rejected(base_url):
    with pytest.raises(urllib.error.HTTPError) as err:
        _post(f"{base_url}/api/profiles", {"profile": "../../etc/passwd"})
    assert err.value.code == 400


def test_static_files_are_served_with_a_content_type(base_url):
    with urllib.request.urlopen(f"{base_url}/app.js", timeout=5) as response:
        assert response.status == 200
        assert "javascript" in response.headers["Content-Type"]
        assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_unknown_static_path_is_not_a_file_read(base_url):
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(f"{base_url}/../conartist/app.py", timeout=5)
    assert err.value.code == 404


def test_stats_reads_cold_and_warm_profiles(base_url):
    # `scripts/measure.py` asks this before it starts, and the name does not
    # exist yet. A 404 there would make the measurement script unusable.
    cold = _get(f"{base_url}/api/stats?profile=Unknown")
    assert cold["drills"] == 0

    _post(f"{base_url}/api/profiles", {"profile": "Measured"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Measured"})["drill"]
    _post(
        f"{base_url}/api/answer",
        {"profile": "Measured", "key": drill["key"], "action": "ignore"},
    )
    warm = _get(f"{base_url}/api/stats?profile=Measured")
    assert warm["drills"] == 1
    assert warm["correct"] == 1


def test_stats_requires_a_name(base_url):
    with pytest.raises(urllib.error.HTTPError) as caught:
        _get(f"{base_url}/api/stats?profile=")
    assert caught.value.code == 400


def test_coach_explains_the_same_answer_from_the_cache(base_url, monkeypatch):
    """The route is reachable by anyone who has answered a drill. Asking for
    the same explanation twice must not buy the model twice while the answer
    is in the cache."""
    calls: list[int] = []

    def complete(*args, **kwargs):
        calls.append(1)
        return "The fee was the tell."

    monkeypatch.setattr(coach.model, "complete", complete)
    _post(f"{base_url}/api/profiles", {"profile": "Twice"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Twice"})["drill"]
    _post(
        f"{base_url}/api/answer",
        {"profile": "Twice", "key": drill["key"], "action": "pay"},
    )
    first = _post(
        f"{base_url}/api/coach",
        {"profile": "Twice", "key": drill["key"], "action": "pay"},
    )
    second = _post(
        f"{base_url}/api/coach",
        {"profile": "Twice", "key": drill["key"], "action": "pay"},
    )
    assert first["coach"] == second["coach"] == "The fee was the tell."
    assert len(calls) == 1


def test_the_profile_list_cannot_be_read_by_a_stranger(base_url):
    """A list of family names is not something a public demo hands out."""
    with pytest.raises(urllib.error.HTTPError) as err:
        _get(f"{base_url}/api/profiles")
    assert err.value.code == 404
