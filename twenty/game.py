import threading
import uuid
from typing import Callable

from twenty import rules
from twenty.graph import build_graph

KEYS = ("secret_id", "history", "used", "hinted", "status")


class Busy(Exception):
    pass


def fresh_state(secret_id: str) -> dict:
    return {"secret_id": secret_id, "history": [], "used": 0, "hinted": False, "status": "playing"}


def view_of(game_id: str, state: dict) -> dict:
    secret = rules.BY_ID[state["secret_id"]]
    status = state.get("status", "playing")
    used = state.get("used", 0)
    return {"id": game_id, "category": secret["category"], "history": list(state.get("history", [])),
            "used": used, "max": rules.MAX_QUESTIONS, "status": status,
            "hinted": bool(state.get("hinted")),
            "hint_ready": status == "playing" and used >= rules.HINT_AFTER and not state.get("hinted"),
            "answer": secret["name"] if status != "playing" else None}


def check(state: dict, turn: dict) -> None:
    if state.get("status", "playing") != "playing":
        raise rules.BadMove("Game over. Start a new one.")
    if turn["action"] not in ("ask", "guess", "hint"):
        raise rules.BadMove("Unknown move.")
    if turn["action"] == "hint":
        if state.get("hinted"):
            raise rules.BadMove("You have already used your hint.")
        if state.get("used", 0) < rules.HINT_AFTER:
            raise rules.BadMove(f"A hint unlocks after {rules.HINT_AFTER} questions.")


class Store:
    def __init__(self, load: Callable[[str], dict | None] | None = None,
                 save: Callable[[str, dict], None] | None = None):
        self.graph = build_graph()
        self.memory: dict[str, dict] = {}
        self.load = load or self.memory.get
        self.save = save or self.memory.__setitem__
        self.locks: dict[str, threading.Lock] = {}
        self.guard = threading.Lock()

    def lock(self, game_id: str) -> threading.Lock:
        with self.guard:
            return self.locks.setdefault(game_id, threading.Lock())

    def create(self, secret_id: str | None = None) -> str:
        game_id = uuid.uuid4().hex
        self.save(game_id, fresh_state(secret_id or rules.pick_secret()))
        return game_id

    def state(self, game_id: str) -> dict:
        state = self.load(game_id)
        if state is None:
            raise KeyError(game_id)
        return state

    def play(self, game_id: str, turn: dict) -> dict:
        lock = self.lock(game_id)
        if not lock.acquire(blocking=False):
            raise Busy("The host is still answering your last move.")
        try:
            state = self.state(game_id)
            check(state, turn)
            if turn["action"] in ("ask", "guess"):
                turn = {"action": turn["action"], "text": rules.clean_line(turn.get("text", ""))}
            result = self.graph.invoke({**{key: state[key] for key in KEYS if key in state}, "turn": turn})
            new_state = {key: result.get(key, state.get(key)) for key in KEYS}
            self.save(game_id, new_state)
            return view_of(game_id, new_state)
        finally:
            lock.release()

    def view(self, game_id: str) -> dict:
        return view_of(game_id, self.state(game_id))
