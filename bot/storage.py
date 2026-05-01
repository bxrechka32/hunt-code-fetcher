"""Tiny JSON-backed storage for tokens and active lobby state."""
from __future__ import annotations

import json
import os
import secrets
import threading
from dataclasses import dataclass, field, asdict
from typing import Optional


_LOCK = threading.RLock()


@dataclass
class State:
    # discord_user_id -> companion api token
    tokens: dict[str, str] = field(default_factory=dict)
    # discord_user_id -> voice channel id for the lobby they own
    lobbies: dict[str, int] = field(default_factory=dict)


class Storage:
    def __init__(self, path: str) -> None:
        self.path = path
        self.state = State()
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self.path):
            return
        with open(self.path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        self.state = State(
            tokens={str(k): str(v) for k, v in raw.get("tokens", {}).items()},
            lobbies={str(k): int(v) for k, v in raw.get("lobbies", {}).items()},
        )

    def _save(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(self.state), f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def issue_token(self, user_id: int) -> str:
        with _LOCK:
            token = secrets.token_urlsafe(24)
            self.state.tokens[str(user_id)] = token
            self._save()
            return token

    def revoke_token(self, user_id: int) -> None:
        with _LOCK:
            self.state.tokens.pop(str(user_id), None)
            self._save()

    def user_for_token(self, token: str) -> Optional[int]:
        with _LOCK:
            for uid, tok in self.state.tokens.items():
                if secrets.compare_digest(tok, token):
                    return int(uid)
            return None

    def set_lobby(self, user_id: int, channel_id: int, nick: str = None):
        with _LOCK:                       # ← 4 пробела
            self.state.lobbies[str(user_id)] = channel_id
            if nick:
                if not hasattr(self.state, 'nicks'):
                    self.state.nicks = {}
                self.state.nicks[str(user_id)] = nick
            self._save()

    def get_lobby(self, user_id: int) -> Optional[int]:
        with _LOCK:
            cid = self.state.lobbies.get(str(user_id))
            return int(cid) if cid is not None else None

    def clear_lobby(self, user_id: int) -> None:
        with _LOCK:
            self.state.lobbies.pop(str(user_id), None)
            self._save()

    def owner_of(self, channel_id: int) -> Optional[int]:
        with _LOCK:
            for uid, cid in self.state.lobbies.items():
                if int(cid) == int(channel_id):
                    return int(uid)
            return None

    def get_user_nick(self, user_id: int) -> Optional[str]:
        """Возвращает ник пользователя сохранённый в лобби."""
        with _LOCK:
            nicks = getattr(self.state, 'nicks', {})
            return nicks.get(str(user_id))