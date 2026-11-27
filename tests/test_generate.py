"""Tests for the model-written drills.

The model is untrusted input. These tests pin the two guarantees the product
rests on: a generated body can never carry a working link or a real-looking
number, and a rejected body leaves no trace.
"""

from __future__ import annotations

import random

import pytest

from conartist import drills, generate, grading, scheduler, store
from conartist.corpus import BY_KEY, VARIANTS, Drill

PARCEL = BY_KEY["parcel-2"]
BANK = BY_KEY["bank-2"]

GOOD_PARCEL = (
    "Parcel NG7712090 is held. A handling fee of N2,100 is due before 6pm. "
    "Settle it at https://swift-depot-fees.invalid/pay"
)


@pytest.fixture()
def conn(tmp_path):
    return store.connect(tmp_path / "gen.db")


def _drill(**overrides) -> Drill:
    fields = {
        "key": "gen-test",
        "category": "parcel",
        "level": 2,
        "sender": "SpeedPost",
        "body": GOOD_PARCEL,
        "flags": ("lookalike_domain", "payment_request", "urgency"),
        "safe_actions": ("ignore", "report"),
        "is_scam": True,
        "origin": "generated",
    }
    fields.update(overrides)
    return Drill(**fields)


# --- what a generated body is allowed to contain -------------------------


def test_a_well_formed_body_is_accepted():
    assert generate.check(GOOD_PARCEL, PARCEL) is None


def test_a_link_outside_the_reserved_tld_is_rejected():
    body = GOOD_PARCEL.replace(".invalid", ".top")
    assert generate.check(body, PARCEL) == "real domain"


def test_a_missing_link_is_rejected_when_the_template_flags_one():
    body = "Parcel NG7712090 is held. A handling fee of N2,100 is due before 6pm."
    assert generate.check(body, PARCEL) == "missing link"


def test_an_unexpected_link_is_rejected_when_the_template_has_none():
    body = (
        "Your statement for October is ready in the app. Nothing to do. "
        "See https://mybank-ng.statements.invalid/view"
    )
    assert generate.check(body, BY_KEY["legit-bank"]) == "unexpected link"


def test_a_real_looking_account_number_is_rejected():
    body = (
        "Parcel NG7712090 is held. Pay the N2,100 fee to account 0123456789 "
        "before 6pm. https://swift-depot-fees.invalid/pay"
    )
    assert generate.check(body, PARCEL) == "real-looking number"


def test_the_synthetic_number_range_is_allowed():
    body = (
        "Parcel NG7712090 is held. Pay the N2,100 fee before 6pm or call "
        "+234 812 000 0043. https://swift-depot-fees.invalid/pay"
    )
    assert generate.check(body, PARCEL) is None


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("too short", "length"),
        (
            "Line one\nLine two, and this one is long enough to pass the length check.",
            "not one line",
        ),
        ("Café parcel NG7712090 fee of N2,100 is due before 6pm.", "not ascii"),
        (
            "**Parcel** NG7712090 fee N2,100 due before 6pm. https://a.invalid/x",
            "markdown",
        ),
    ],
)
def test_structural_rules(body, reason):
    assert generate.check(body, PARCEL) == reason


def test_a_body_without_the_flagged_cue_is_rejected():
    body = (
        "Your parcel NG7712090 has arrived at our depot. Collection closes "
        "today. https://swift-depot-fees.invalid/pay"
    )
    assert generate.check(body, PARCEL) == "missing cue for payment_request"


def test_a_body_equal_to_the_template_is_rejected():
    template = _drill(body=GOOD_PARCEL, flags=("lookalike_domain", "payment_request"))
    assert generate.check(GOOD_PARCEL, template) == "identical to template"


def test_every_written_drill_also_uses_the_reserved_tld():
    for drill in VARIANTS:
        for host in generate.HOST_RE.findall(drill.body):
            assert host.endswith(".invalid"), drill.key


# --- turning a model reply into a drill ----------------------------------


def test_from_template_keeps_the_answer_key_and_marks_the_origin(monkeypatch):
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: GOOD_PARCEL)
    produced = generate.from_template(PARCEL)
    assert produced is not None
    assert produced.key.startswith("gen-")
    assert produced.category == PARCEL.category
    assert produced.level == PARCEL.level
    assert produced.flags == PARCEL.flags
    assert produced.safe_actions == PARCEL.safe_actions
    assert produced.origin == "generated"


def test_from_template_rejects_a_body_the_code_dislikes(monkeypatch):
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: "lol no")
    assert generate.from_template(PARCEL) is None


def test_from_template_returns_none_when_the_model_is_unavailable(monkeypatch):
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: None)
    assert generate.from_template(PARCEL) is None


def test_key_for_is_stable_and_prefixed():
    assert generate.key_for(GOOD_PARCEL) == generate.key_for(GOOD_PARCEL)
    assert generate.key_for(GOOD_PARCEL).startswith("gen-")


# --- storage and selection ----------------------------------------------


def test_a_stored_drill_can_be_graded_after_a_restart(tmp_path, monkeypatch):
    path = tmp_path / "p.db"
    conn = store.connect(path)
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: GOOD_PARCEL)
    produced = generate.from_template(PARCEL)
    assert produced is not None
    assert store.save_variant(conn, produced) is True
    conn.close()

    again = store.connect(path)
    found = drills.drill_by_key(again, produced.key)
    verdict = grading.grade(found, "pay")
    assert verdict.score == 0
    assert "urgency" in verdict.flags


def test_saving_the_same_body_twice_is_a_no_op(conn):
    produced = _drill()
    assert store.save_variant(conn, produced) is True
    assert store.save_variant(conn, produced) is False
    assert store.variant_count(conn) == 1


def test_selection_can_return_a_stored_drill(conn):
    store.ensure_profile(conn, "Mum")
    for level in (1, 2, 3):
        store.save_variant(
            conn,
            _drill(
                key=f"gen-parcel-{level}",
                level=level,
                body=GOOD_PARCEL + f" Ref {level}.",
            ),
        )
    rng = random.Random(11)
    picks = [drills.choose(conn, "Mum", rng).origin for _ in range(200)]
    assert "generated" in picks


def test_unknown_key_raises(conn):
    with pytest.raises(KeyError):
        drills.drill_by_key(conn, "gen-does-not-exist")


# --- the scheduler --------------------------------------------------------


def test_top_up_stores_what_the_model_wrote(conn, monkeypatch):
    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: GOOD_PARCEL)
    produced = scheduler.top_up(conn, limit=1, rng=random.Random(2))
    assert len(produced) == 1
    assert store.variant_count(conn) == 1


def test_top_up_does_nothing_without_a_connector(conn, monkeypatch):
    monkeypatch.setattr(scheduler.model, "available", lambda: False)
    assert scheduler.top_up(conn) == []
    assert store.variant_count(conn) == 0


def test_top_up_respects_its_limit(conn, monkeypatch):
    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    bodies = iter(
        [
            GOOD_PARCEL,
            GOOD_PARCEL.replace("N2,100", "N2,200"),
            GOOD_PARCEL.replace("N2,100", "N2,300"),
        ]
    )
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: next(bodies))
    produced = scheduler.top_up(conn, limit=2, rng=random.Random(3))
    assert len(produced) == 2


def test_thin_slots_shrink_as_the_shelf_fills(conn):
    before = len(scheduler.thin_slots(conn))
    assert before == len(scheduler.SLOTS)
    store.save_variant(conn, _drill())
    assert len(scheduler.thin_slots(conn)) == before - 1
