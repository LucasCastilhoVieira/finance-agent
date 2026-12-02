import time
from collections import OrderedDict
from typing import Callable


class ConversationMemory:
    def __init__(
        self,
        max_messages: int,
        max_sessions: int,
        ttl_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._max_messages = max_messages
        self._max_sessions = max_sessions
        self._ttl = ttl_seconds
        self._clock = clock
        self._sessions: OrderedDict[str, tuple[float, list[dict]]] = OrderedDict()

    def get(self, session_id: str) -> list[dict]:
        self._evict_expired()
        entry = self._sessions.get(session_id)
        if entry is None:
            return []
        self._sessions.move_to_end(session_id)
        return [dict(message) for message in entry[1]]

    def append_turn(self, session_id: str, user_message: str, assistant_message: str) -> None:
        history = self.get(session_id)
        history += [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": assistant_message},
        ]
        history = history[-self._max_messages :]

        if history and history[0]["role"] != "user":
            history = history[1:]
        self._sessions[session_id] = (self._clock(), history)
        self._sessions.move_to_end(session_id)
        while len(self._sessions) > self._max_sessions:
            self._sessions.popitem(last=False)

    def clear(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def _evict_expired(self) -> None:
        now = self._clock()
        expired = [sid for sid, (ts, _) in self._sessions.items() if now - ts > self._ttl]
        for sid in expired:
            del self._sessions[sid]
