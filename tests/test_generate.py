"""Tests for the model-written drills.

The model is untrusted input. These tests pin the two guarantees the product
rests on: a generated body can never carry a working link or a real-looking
number, and a rejected body leaves no trace.
"""

from __future__ import annotations

import random
import sqlite3

import pytest

from conartist import drills, generate, grading, scheduler, store
from conartist.corpus import BY_KEY, VARIANTS, Drill

PARCEL = BY_KEY["parcel-2"]
BANK = BY_KEY["bank-2"]
# A scam template with no address in it, so the prompt must forbid adding one.
LINKLESS = next(d for d in VARIANTS if d.is_scam and "lookalike_domain" not in d.flags)

GOOD_PARCEL = (
    "Parcel NL7712090 is held. A handling fee of $21.00 is due before 6pm. "
    "Settle it at https://northline-fees.invalid/pay"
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


@pytest.mark.parametrize(
    "url",
    [
        # Both read as ".invalid" to a substring check and both open evil.com.
        "https://evil.com?.invalid/pay",
        "https://x.invalid@evil.com/pay",
        "https://evil.com/.invalid/pay",
    ],
)
def test_a_url_that_only_reads_like_the_reserved_tld_is_rejected(url):
    body = (
        "Parcel NL7712090 is held. A handling fee of $21.00 is due before 6pm. "
        f"Settle it at {url}"
    )
    assert generate.check(body, PARCEL) == "real domain"


def test_a_bare_real_domain_is_rejected_even_when_no_link_is_expected():
    body = (
        "Your statement for October is ready in the app. Nothing to do. "
        "Questions go to meridian-bank.com"
    )
    assert generate.check(body, BY_KEY["legit-bank"]) == "real domain"


def test_a_bare_reserved_host_is_allowed():
    body = (
        "Parcel NL7712090 is held. A handling fee of $21.00 is due before 6pm. "
        "Settle it at northline-fees.invalid/pay"
    )
    assert generate.check(body, PARCEL) is None


def test_a_missing_link_is_rejected_when_the_template_flags_one():
    body = "Parcel NL7712090 is held. A handling fee of $21.00 is due before 6pm."
    assert generate.check(body, PARCEL) == "missing link"


def test_an_unexpected_link_is_rejected_when_the_template_has_none():
    body = (
        "Your statement for October is ready in the app. Nothing to do. "
        "See https://meridian.statements.invalid/view"
    )
    assert generate.check(body, BY_KEY["legit-bank"]) == "unexpected link"


def test_a_real_looking_account_number_is_rejected():
    body = (
        "Parcel NL7712090 is held. Pay the $21.00 fee to account 0123456789 "
        "before 6pm. https://northline-fees.invalid/pay"
    )
    assert generate.check(body, PARCEL) == "real-looking number"


def test_the_synthetic_number_range_is_allowed():
    body = (
        "Parcel NL7712090 is held. Pay the $21.00 fee before 6pm or call "
        "+44 7700 900 043. https://northline-fees.invalid/pay"
    )
    assert generate.check(body, PARCEL) is None


@pytest.mark.parametrize(
    "number",
    [
        "(555) 123-4567",
        "555.123.4567",
        "555 123 4567",
        "555,123,4567",
        "+44 20 7946 0958",
    ],
)
def test_a_number_cannot_hide_behind_punctuation(number):
    """Separators are a habit, not a guarantee. A parenthesised or dotted
    number is still a number a person could dial."""
    body = (
        f"Parcel NL7712090 is held. Ring {number} before 6pm or it goes back. "
        "This is the last notice we send."
    )
    assert generate.check(body, LINKLESS) == "real-looking number"


def test_the_agent_stops_writing_once_the_daily_budget_is_spent(conn, monkeypatch):
    """One family needs a few wordings a day. A loop of misses, or a loop of
    profiles, does not get unlimited model calls. The attempt is counted before
    the call, so a generation that is rejected still spends its slot."""
    for _ in range(scheduler.MAX_WRITES_PER_DAY):
        assert store.reserve_write(
            conn, scheduler.MAX_WRITES_PER_DAY, scheduler.DAY_SECONDS
        )
    assert scheduler.budget_left(conn) == 0

    def explode(*args, **kwargs):
        raise AssertionError("the model was called past the daily budget")

    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    monkeypatch.setattr(generate, "from_template", explode)
    # `targeted` opens the app's own connection; point it at this test's file.
    monkeypatch.setattr(store, "thread_conn", lambda: conn)

    assert scheduler.top_up(conn) == []
    assert scheduler.targeted(PARCEL, "Spent", "because") is None


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("too short", "length"),
        (
            "Line one\nLine two, and this one is long enough to pass the length check.",
            "not one line",
        ),
        ("Café parcel NL7712090 fee of $21.00 is due before 6pm.", "not ascii"),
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
        "Your parcel NL7712090 has arrived at our depot. Collection closes "
        "today. https://northline-fees.invalid/pay"
    )
    assert generate.check(body, PARCEL) == "missing cue for payment_request"


def test_a_body_equal_to_the_template_is_rejected():
    template = _drill(body=GOOD_PARCEL, flags=("lookalike_domain", "payment_request"))
    assert generate.check(GOOD_PARCEL, template) == "identical to template"


def test_a_model_that_copies_the_prompt_labels_is_rejected():
    """The model once answered with "SENDER: ... MESSAGE: ..." because the
    prompt showed the template that way. Notes about a message are not a
    message, and they would have been shown to the learner as one."""
    body = "SENDER: SpeedPost MESSAGE: Pay $21.00 at https://a.invalid/pay today."
    assert generate.check(body, PARCEL) == "prompt labels left in"


def test_a_reference_number_with_a_hash_is_not_markdown():
    body = GOOD_PARCEL.replace("NL7712090", "ref #1234567")
    assert generate.check(body, PARCEL) is None


def test_typographic_punctuation_is_folded_before_the_check():
    """A phone keyboard writes ’ and “, not ' and \". Rejecting those would
    throw away good drills for a reason that is not about safety."""
    assert generate._tidy("I\u2019ll pay \u201cnow\u201d \u2014 today") == (
        'I\'ll pay "now" - today'
    )


def test_a_body_without_a_link_is_told_not_to_add_one():
    """The template has no address, so the prompt must say so: the model added
    one anyway, and a link changes what the drill is testing."""
    prompt = generate.build_prompt(LINKLESS)
    assert "must not contain a web address" in prompt
    assert "must contain one web address" not in prompt


def test_a_body_that_needs_a_link_is_told_which_kind():
    prompt = generate.build_prompt(PARCEL)
    assert "must contain one web address" in prompt
    assert ".invalid" in prompt


def test_the_prompt_names_the_warning_signs_in_plain_english():
    prompt = generate.build_prompt(PARCEL)
    assert "authority_claim" not in prompt
    assert "It asks you to move money" in prompt


def test_every_written_drill_also_uses_the_reserved_tld():
    for drill in VARIANTS:
        for host in generate.hosts(drill.body):
            assert host.endswith(".invalid"), f"{drill.key}: {host}"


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


def test_a_stored_drill_keeps_how_it_arrived(conn):
    written = _drill(channel="whatsapp", handle="+44 7700 900 155")
    assert store.save_variant(conn, written) is True

    back = drills.drill_by_key(conn, written.key)
    assert (back.channel, back.handle) == ("whatsapp", "+44 7700 900 155")


def test_a_drill_written_for_one_person_stays_off_the_shared_shelf(conn):
    """Mum's message must never appear to Dad with someone else's reason."""
    personal = _drill(key="gen-for-mum", reason="New wording of the parcel trick.")
    assert store.save_variant(conn, personal, target_profile="Mum") is True

    assert store.load_variants(conn) == []
    assert scheduler.thin_slots(conn) == list(scheduler.SLOTS)
    assert store.pending_target(conn, "Mum").key == personal.key

    store.ensure_profile(conn, "Dad")
    seen = {drills.choose(conn, "Dad", random.Random(n)).key for n in range(40)}
    assert personal.key not in seen


def test_an_old_database_gains_the_new_columns(tmp_path):
    """A Sprite that has been running keeps its database, so a new column has
    to be added in place instead of asking the owner to start over."""
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript(
        """
        CREATE TABLE variants (
            key TEXT PRIMARY KEY, category TEXT NOT NULL, level INTEGER NOT NULL,
            sender TEXT NOT NULL, body TEXT NOT NULL, flags TEXT NOT NULL,
            safe_actions TEXT NOT NULL, origin TEXT NOT NULL, created_at REAL NOT NULL
        );
        """
    )
    old.execute(
        """INSERT INTO variants
               (key, category, level, sender, body, flags, safe_actions,
                origin, created_at)
           VALUES ('old-1', 'parcel', 1, 'SpeedPost', ?, '["urgency"]',
                   '["ignore"]', 'generated', 1.0)""",
        (GOOD_PARCEL,),
    )
    old.commit()
    old.close()

    conn = store.connect(path)
    back = drills.drill_by_key(conn, "old-1")
    assert back.channel == "sms"
    assert back.handle == ""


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
            GOOD_PARCEL.replace("$21.00", "$22.00"),
            GOOD_PARCEL.replace("$21.00", "$23.00"),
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


# --- a drill written for one person --------------------------------------

MISS = "New wording of the delivery fees trick you just missed."


def test_a_miss_is_answered_with_a_drill_written_for_that_person(tmp_path, monkeypatch):
    """The agent half of the product, end to end, without a network call.

    A mistake is a signal about one person. The scheduler turns it into a new
    wording of the same trick, the store marks who it is for, and selection
    serves it before anything else. This is the difference between a quiz and
    an agent that noticed.
    """
    monkeypatch.setenv("CONARTIST_DB", str(tmp_path / "target.db"))
    conn = store.thread_conn()
    store.ensure_profile(conn, "Mum")

    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: GOOD_PARCEL)

    written = scheduler.targeted(PARCEL, "Mum", MISS)
    assert written is not None
    assert written.reason == MISS

    pending = store.pending_target(conn, "Mum")
    assert pending is not None
    assert pending.key == written.key

    picked = drills.choose(conn, "Mum")
    assert picked.key == written.key
    assert picked.reason == MISS


def test_the_targeted_drill_is_served_once(tmp_path, monkeypatch):
    monkeypatch.setenv("CONARTIST_DB", str(tmp_path / "once.db"))
    conn = store.thread_conn()
    store.ensure_profile(conn, "Mum")
    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    monkeypatch.setattr(generate.model, "complete", lambda *a, **k: GOOD_PARCEL)

    written = scheduler.targeted(PARCEL, "Mum", MISS)
    assert written is not None
    assert drills.choose(conn, "Mum").key == written.key

    store.record(conn, "Mum", written, "report", "correct", 1)
    assert store.pending_target(conn, "Mum") is None
    assert drills.choose(conn, "Mum").key != written.key


def test_only_one_drill_waits_per_person(tmp_path, monkeypatch):
    """Spending on a second message nobody will see is spend without a learner."""
    monkeypatch.setenv("CONARTIST_DB", str(tmp_path / "one.db"))
    store.thread_conn()
    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    calls: list[str] = []

    def counted(prompt, **kwargs):
        calls.append(prompt)
        return GOOD_PARCEL

    monkeypatch.setattr(generate.model, "complete", counted)

    assert scheduler.targeted(PARCEL, "Mum", MISS) is not None
    assert scheduler.targeted(PARCEL, "Mum", MISS) is None
    assert len(calls) == 1


def test_a_genuine_message_teaches_nothing_to_write(tmp_path, monkeypatch):
    monkeypatch.setenv("CONARTIST_DB", str(tmp_path / "genuine.db"))
    store.thread_conn()
    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    monkeypatch.setattr(
        generate.model, "complete", lambda *a, **k: pytest.fail("model was called")
    )
    assert scheduler.targeted(BY_KEY["legit-clinic"], "Mum", MISS) is None


def test_a_rejected_generation_still_spends_its_slot(conn, monkeypatch):
    """One slot left, and the model writes something the validator throws
    away. The run must stop, not walk to the next slot with a free pass."""
    for _ in range(scheduler.MAX_WRITES_PER_DAY - 1):
        assert store.reserve_write(
            conn, scheduler.MAX_WRITES_PER_DAY, scheduler.DAY_SECONDS
        )

    calls: list[int] = []

    def rejected(*args, **kwargs):
        calls.append(1)
        return None

    monkeypatch.setattr(scheduler.model, "available", lambda: True)
    monkeypatch.setattr(generate, "from_template", rejected)

    assert scheduler.top_up(conn, limit=10) == []
    assert len(calls) == 1
    assert scheduler.budget_left(conn) == 0


def test_the_last_slot_cannot_be_taken_twice(conn):
    """The reservation is one INSERT ... SELECT, so the count it checks and the
    row it writes cannot be split by another request."""
    for _ in range(scheduler.MAX_WRITES_PER_DAY):
        assert store.reserve_write(
            conn, scheduler.MAX_WRITES_PER_DAY, scheduler.DAY_SECONDS
        )
    assert not store.reserve_write(
        conn, scheduler.MAX_WRITES_PER_DAY, scheduler.DAY_SECONDS
    )
