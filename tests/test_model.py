"""Tests for connector discovery and the coach's use of it.

Both are thin, but they decide whether the AI half of the product works at all,
and they must never make a real network call in a test run.
"""

from __future__ import annotations

import pytest

from conartist import coach, model
from conartist.corpus import BY_KEY
from conartist.grading import grade


@pytest.fixture(autouse=True)
def clean_discovery():
    model.forget_connection()
    yield
    model.forget_connection()


def fake_list(*connections: dict):
    return lambda url, timeout=10.0: {"connections": list(connections)}


def test_a_provider_connection_is_found(monkeypatch):
    monkeypatch.setattr(
        model,
        "_get_json",
        fake_list(
            {
                "provider": "openrouter",
                "name": "openrouter",
                "gateway_base_url": "https://api.sprites.dev/v1/gateway/openrouter/conn_1",
            }
        ),
    )
    found = model.connection()
    assert found is not None
    assert found.label == "openrouter"
    assert found.base.endswith("/conn_1")
    assert found.chat == "/v1/chat/completions"
    assert model.available()


def test_a_custom_api_connector_named_openrouter_is_found(monkeypatch):
    """A custom API connector keeps the base URL the owner typed, so its route
    is the plain one and not the versioned path the Sprites provider uses."""
    monkeypatch.setattr(
        model,
        "_get_json",
        fake_list(
            {
                "provider": "custom_api",
                "name": "openrouter",
                "gateway_base_url": "https://api.sprites.dev/v1/gateway/custom_api/conn_9",
            }
        ),
    )
    found = model.connection()
    assert found is not None
    assert found.chat == "/chat/completions"
    assert model.available()


def test_an_unrelated_connector_is_ignored(monkeypatch):
    monkeypatch.setattr(
        model,
        "_get_json",
        fake_list(
            {
                "provider": "github",
                "name": "github",
                "gateway_base_url": "https://api.sprites.dev/v1/gateway/github/conn_2",
            }
        ),
    )
    assert model.connection() is None
    assert not model.available()


def test_no_connections_is_not_an_error(monkeypatch):
    monkeypatch.setattr(model, "_get_json", fake_list())
    assert model.connection() is None
    assert model.cached_name() == ""


def test_a_non_https_gateway_url_is_refused(monkeypatch):
    monkeypatch.setattr(
        model,
        "_get_json",
        fake_list(
            {
                "provider": "openrouter",
                "name": "openrouter",
                "gateway_base_url": "http://evil.example/gateway",
            }
        ),
    )
    assert model.connection() is None


def test_a_failed_completion_keeps_the_connector(monkeypatch):
    """A rejected sample is not a missing connector. Forgetting the endpoint on
    every failure flipped the header to "Code only" and stopped the next
    targeted drill, because the cache was empty when the next miss arrived."""
    monkeypatch.setattr(
        model,
        "_get_json",
        fake_list(
            {
                "provider": "openrouter",
                "name": "openrouter",
                "gateway_base_url": "https://api.sprites.dev/v1/gateway/openrouter/conn_1",
            }
        ),
    )
    monkeypatch.setattr(model, "_chat", lambda *a, **k: None)
    assert model.connection() is not None
    assert model.complete("hello", fallback=False) is None
    assert model.cached_name() == model.PRIMARY_MODEL


def test_a_failed_refresh_does_not_hide_a_connector_found_before(monkeypatch):
    """The badge and the "writing a drill" line read the last connector found.

    A refresh that fails for a moment used to empty the cache, so the page said
    "Code only" and a miss said nothing was being written, on a machine whose
    connector was answering.
    """
    found = {
        "provider": "openrouter",
        "name": "openrouter",
        "gateway_base_url": "https://api.sprites.dev/v1/gateway/openrouter/conn_1",
    }
    monkeypatch.setattr(model, "_get_json", fake_list(found))
    assert model.connection(refresh=True) is not None
    assert model.cached_name() == model.PRIMARY_MODEL

    monkeypatch.setattr(model, "_get_json", fake_list())
    assert model.connection(refresh=True) is None
    assert model.cached_name() == model.PRIMARY_MODEL


def test_complete_returns_none_without_a_connector(monkeypatch):
    monkeypatch.setattr(model, "_get_json", fake_list())
    assert model.complete("hello") is None


# --- the coach ------------------------------------------------------------


def test_a_correct_answer_gets_no_explanation(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(model, "complete", lambda prompt, **k: calls.append(prompt))

    verdict = grade(BY_KEY["parcel-1"], "ignore")
    assert coach.coach(BY_KEY["parcel-1"], verdict) is None
    assert calls == []


def test_a_wrong_answer_is_explained_from_the_verdict(monkeypatch):
    prompts: list[str] = []

    def fake(prompt: str, **kwargs) -> str:
        prompts.append(prompt)
        return "You clicked a lookalike address."

    monkeypatch.setattr(model, "complete", fake)
    drill = BY_KEY["parcel-1"]
    verdict = grade(drill, "open_link")
    text = coach.coach(drill, verdict)

    assert text == "You clicked a lookalike address."
    assert len(prompts) == 1
    assert "web address" in prompts[0]
    assert drill.body in prompts[0]


def test_an_unavailable_model_simply_returns_none(monkeypatch):
    monkeypatch.setattr(model, "complete", lambda prompt, **k: None)
    drill = BY_KEY["bank-1"]
    assert coach.coach(drill, grade(drill, "share_details")) is None


def test_a_connector_is_found_on_a_machine_that_just_booted(monkeypatch):
    """Regression: "never looked up" was stored as 0.0, which is a real
    monotonic clock value for the first five minutes after boot, so the lookup
    was skipped exactly when the Sprite had just woken up."""
    monkeypatch.setattr(model.time, "monotonic", lambda: 4.0)
    monkeypatch.setattr(
        model,
        "_get_json",
        fake_list(
            {
                "provider": "custom_api",
                "name": "openrouter",
                "gateway_base_url": "https://api.sprites.dev/v1/gateway/custom_api/conn_1",
            }
        ),
    )
    assert model.connection() is not None
    assert model.cached_name() == model.PRIMARY_MODEL
