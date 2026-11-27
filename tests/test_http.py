"""End-to-end tests against a real HTTP server.

These exist because the browser is the product here. They check the two things
that would be embarrassing to get wrong: the answer key never reaches the
browser, and the server survives the threaded request pattern it actually runs.
"""

from __future__ import annotations

import json
import threading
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
    server = app.make_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    yield f"http://{host}:{port}"
    server.shutdown()
    server.server_close()
    monkey.undo()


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


def test_action_list_matches_the_corpus(base_url):
    from conartist.corpus import ACTIONS

    listed = _get(f"{base_url}/api/actions")["actions"]
    assert [a["id"] for a in listed] == list(ACTIONS)
    assert [a["label"] for a in listed] == list(ACTIONS.values())


def test_drill_response_never_contains_the_answer_key(base_url):
    _post(f"{base_url}/api/profiles", {"profile": "Mum"})
    drill = _post(f"{base_url}/api/drill", {"profile": "Mum"})["drill"]
    assert set(drill) == {"key", "category", "level", "sender", "body", "origin"}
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
