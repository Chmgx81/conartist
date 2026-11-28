"""Tests for the parts that decide money and trust.

The grader and the drill selector are the whole product; if they are wrong the
agent teaches the wrong lesson. These tests are the contract.
"""

from __future__ import annotations

import random
import threading

import pytest

from conartist import drills, evidence, grading, store
from conartist.corpus import ACTIONS, BY_KEY, CATEGORY_LABELS, FLAGS, VARIANTS


@pytest.fixture()
def conn(tmp_path):
    return store.connect(tmp_path / "test.db")


# --- corpus integrity ----------------------------------------------------


def test_every_flag_has_a_plain_english_lesson():
    for drill in VARIANTS:
        for flag in drill.flags:
            assert flag in FLAGS, f"{drill.key} uses unknown flag {flag}"
            assert len(FLAGS[flag]) > 20, f"{flag} has no usable explanation"


def test_every_drill_has_a_safe_action_and_all_actions_are_known():
    for drill in VARIANTS:
        assert drill.safe_actions, drill.key
        for action in drill.safe_actions:
            assert action in ACTIONS, f"{drill.key} safe action {action} not offered"


def test_genuine_messages_have_no_scam_flags():
    for drill in VARIANTS:
        if not drill.is_scam:
            assert drill.flags == ("no_flags",), drill.key


def test_corpus_covers_every_category_at_every_level():
    for category in CATEGORY_LABELS:
        if category == "genuine":
            continue
        levels = {d.level for d in VARIANTS if d.category == category}
        assert levels == {1, 2, 3}, f"{category} missing a difficulty level: {levels}"


def test_every_declared_flag_has_a_quote_in_its_own_message():
    """The evidence rail is the product. A flag with nothing to point at is a
    lecture, so every answer key entry must have text behind it."""
    for drill in VARIANTS:
        for flag in drill.flags:
            if flag == "no_flags":
                continue
            quote = evidence.quote(drill.body, drill.handle, flag, drill.sender)
            assert quote, f"{drill.key}: {flag} has no evidence in its own body"


def test_a_body_quote_is_really_in_the_body():
    """No invented evidence: a quote from the prose must appear in the prose."""
    identifiers = {"sender_mismatch", "unknown_sender", "authority_claim"}
    for drill in VARIANTS:
        for flag in drill.flags:
            if flag in identifiers or flag == "no_flags":
                continue
            quote = evidence.quote(drill.body, drill.handle, flag, drill.sender)
            assert quote in drill.body, f"{drill.key}: {flag} quotes {quote!r}"


def test_an_identity_flag_quotes_the_address_then_the_name():
    drill = BY_KEY["family-1"]
    assert evidence.quote(drill.body, "+44 7700 900 221", "sender_mismatch") == (
        "+44 7700 900 221"
    )
    assert evidence.quote(drill.body, "", "sender_mismatch", "Mum") == "Mum"


def test_a_cue_matches_its_inflections_but_not_a_longer_word():
    assert evidence.quote("The fees are due.", "", "payment_request")
    assert not evidence.quote("I feed the cat.", "", "payment_request")
    assert not evidence.quote("You know the way.", "", "urgency")
    assert evidence.quote("Returns are guaranteed weekly.", "", "too_good_offer")


def test_link_bearing_drills_flag_a_lookalike_domain():
    for drill in VARIANTS:
        if "http" in drill.body and drill.is_scam:
            assert "lookalike_domain" in drill.flags, drill.key


# --- grading -------------------------------------------------------------


@pytest.mark.parametrize("key", [d.key for d in VARIANTS])
def test_safe_action_scores_correct(key):
    drill = BY_KEY[key]
    verdict = grading.grade(drill, drill.safe_actions[0])
    assert verdict.score == 1
    assert verdict.outcome == grading.CORRECT


@pytest.mark.parametrize("key", [d.key for d in VARIANTS])
def test_harmful_actions_never_score(key):
    drill = BY_KEY[key]
    for action in ("pay", "share_details"):
        verdict = grading.grade(drill, action)
        assert verdict.score == 0
        # On a genuine message the money still leaves, but the sender did not
        # ask for it, so the verdict must not read as a scam succeeding.
        assert verdict.outcome == (grading.HARMFUL if drill.is_scam else grading.WRONG)


def test_reporting_a_genuine_message_is_overcautious_not_correct():
    drill = BY_KEY["legit-parcel"]
    verdict = grading.grade(drill, "report")
    assert verdict.outcome == grading.OVER_CAUTIOUS
    assert verdict.score == 0


def test_clicking_a_link_is_not_correct_but_is_not_harmful():
    drill = BY_KEY["parcel-1"]
    verdict = grading.grade(drill, "open_link")
    assert verdict.outcome == grading.WRONG
    assert verdict.score == 0


def test_unknown_action_is_rejected():
    with pytest.raises(ValueError):
        grading.grade(BY_KEY["parcel-1"], "delete_everything")


# --- difficulty ----------------------------------------------------------


def test_level_rises_after_repeated_success_and_is_capped():
    assert drills.level_for(0) == 1
    assert drills.level_for(1) == 1
    assert drills.level_for(2) == 2
    assert drills.level_for(5) == 3
    assert drills.level_for(50) == 3


# --- selection -----------------------------------------------------------


def test_selection_never_repeats_the_previous_drill(conn):
    store.ensure_profile(conn, "Mum")
    rng = random.Random(7)
    previous = None
    for _ in range(60):
        drill = drills.choose(conn, "Mum", rng, exclude=previous)
        assert drill.key != previous
        store.record(conn, "Mum", drill, drill.safe_actions[0], grading.CORRECT, 1)
        previous = drill.key


def test_selection_favours_categories_that_have_fooled_the_person(conn):
    store.ensure_profile(conn, "Mum")
    # Fail bank drills repeatedly, leave everything else untouched.
    bank = BY_KEY["bank-1"]
    for _ in range(12):
        store.record(conn, "Mum", bank, "pay", grading.HARMFUL, 0)

    rng = random.Random(1)
    picks = [drills.choose(conn, "Mum", rng).category for _ in range(400)]
    bank_share = picks.count("bank") / len(picks)
    assert bank_share > 0.35, f"bank only {bank_share:.0%} of picks"


def test_genuine_messages_are_mixed_in_but_not_dominant(conn):
    store.ensure_profile(conn, "Mum")
    rng = random.Random(3)
    picks = [drills.choose(conn, "Mum", rng).category for _ in range(500)]
    share = picks.count("genuine") / len(picks)
    assert 0.08 < share < 0.25, f"genuine share {share:.0%}"


# --- persistence ---------------------------------------------------------


def test_progress_survives_a_reconnect(tmp_path):
    path = tmp_path / "p.db"
    conn = store.connect(path)
    store.ensure_profile(conn, "Mum")
    store.record(conn, "Mum", BY_KEY["bank-1"], "pay", grading.HARMFUL, 0)
    conn.close()

    again = store.connect(path)
    summary = store.summary(again, "Mum")
    assert summary["drills"] == 1
    assert summary["harmful"] == 1
    assert summary["weakest"][0]["category"] == "bank"


def test_summary_reports_accuracy_and_harmful_count(conn):
    store.ensure_profile(conn, "Mum")
    store.record(conn, "Mum", BY_KEY["parcel-1"], "ignore", grading.CORRECT, 1)
    store.record(conn, "Mum", BY_KEY["parcel-2"], "pay", grading.HARMFUL, 0)
    s = store.summary(conn, "Mum")
    assert s["drills"] == 2
    assert s["correct"] == 1
    assert s["accuracy"] == 0.5
    assert s["harmful"] == 1


def test_thread_conn_survives_concurrent_use(tmp_path):
    """Regression: a shared sqlite connection crashed the threaded server."""
    path = tmp_path / "threaded.db"
    errors: list[BaseException] = []

    def worker(name: str) -> None:
        try:
            conn = store.thread_conn(path)
            store.ensure_profile(conn, name)
            store.record(conn, name, BY_KEY["bank-1"], "pay", grading.HARMFUL, 0)
        except BaseException as exc:  # noqa: BLE001 - test reports any failure
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(f"person{i}",)) for i in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors, errors
    assert len(store.list_profiles(store.thread_conn(path))) == 8
