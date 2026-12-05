import pytest

from twenty import graph, rules
from twenty.game import Store
from twenty.llm import BadReply
from twenty.models import Reply


def ask(store, game_id, text="Does it have a trunk?"):
    return store.play(game_id, {"action": "ask", "text": text})


def test_right_guesses_and_near_misses():
    assert rules.is_correct("elephant", "an Elephant!")
    assert rules.is_correct("bicycle", "the bike")
    assert not rules.is_correct("elephant", "elephant seal")


def test_practice_host_answers_from_facts():
    store = Store()
    game_id = store.create("elephant")
    assert ask(store, game_id)["history"][-1] == {"who": "host", "text": "yes"}


def test_secret_is_hidden_while_playing():
    store = Store()
    game_id = store.create("penguin")
    view = ask(store, game_id, "Is it an animal?")
    assert view["answer"] is None
    assert "penguin" not in str(view).lower()


def test_wrong_guess_costs_a_question_and_right_guess_wins():
    store = Store()
    game_id = store.create("pizza")
    view = store.play(game_id, {"action": "guess", "text": "banana"})
    assert view["used"] == 1 and view["status"] == "playing"
    assert view["history"][-1]["text"] == "No, that is not it."
    view = store.play(game_id, {"action": "guess", "text": "a pizza"})
    assert view["status"] == "won" and view["answer"] == "pizza"


def test_twenty_questions_then_lost_and_locked():
    store = Store()
    game_id = store.create("moon")
    for _ in range(rules.MAX_QUESTIONS):
        view = ask(store, game_id, "Is it heavy?")
    assert view["status"] == "lost"
    assert view["answer"] == "moon"
    assert view["history"][-1]["text"] == "Out of questions. It was moon."
    with pytest.raises(rules.BadMove):
        ask(store, game_id)


def test_hint_rules(monkeypatch):
    store = Store()
    game_id = store.create("guitar")
    with pytest.raises(rules.BadMove):
        store.play(game_id, {"action": "hint"})
    for _ in range(rules.HINT_AFTER):
        ask(store, game_id, "Is it loud?")
    monkeypatch.setattr(graph, "ask_json", lambda *args, **kwargs: type("H", (), {"hint": "It is a guitar."})())
    view = store.play(game_id, {"action": "hint"})
    assert view["history"][-1]["text"] == "Hint: " + rules.fallback_hint("guitar")
    assert "guitar" not in view["history"][-1]["text"].lower()
    with pytest.raises(rules.BadMove):
        store.play(game_id, {"action": "hint"})


def test_unreadable_model_reply_becomes_unclear(monkeypatch):
    def broken(*args, **kwargs):
        raise BadReply("nope")
    monkeypatch.setattr(graph, "ask_json", broken)
    store = Store()
    game_id = store.create("banana")
    assert ask(store, game_id)["history"][-1]["text"] == "unclear"


@pytest.mark.parametrize("text", ["a", "x" * 201])
def test_too_short_or_long_is_refused(text):
    store = Store()
    game_id = store.create("banana")
    with pytest.raises(rules.BadMove):
        ask(store, game_id, text)
    assert store.view(game_id)["used"] == 0


def test_reply_shape_is_strict():
    assert Reply.model_validate({"answer": " Yes. "}).answer == "yes"
    assert Reply.model_validate({"answer": "unsure"}).answer == "unclear"
    with pytest.raises(ValueError):
        Reply.model_validate({"answer": "it is an elephant"})


def test_every_secret_has_six_to_nine_facts():
    for secret in rules.SECRETS:
        assert 6 <= len(secret["facts"]) <= 9
        assert not rules.mentions_secret(secret["id"], rules.fallback_hint(secret["id"]))
