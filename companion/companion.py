"""Hunt Code Fetcher - companion tray app.

Watches the Windows clipboard for a Hunt: Showdown lobby code and
forwards it to the Discord bot. Shows a tray icon with status and
settings (API URL + bearer token from /link).
"""
from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional

import psutil
import pyperclip
import requests
from PIL import Image, ImageDraw
import pystray


APP_NAME = "Hunt Code Fetcher"
HUNT_PROCESS_NAMES = {"huntgame.exe", "hunt.exe"}
CODE_RE = re.compile(r"^\d{4,8}$")
POLL_INTERVAL = 0.5  # seconds
CONFIG_FILE = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "HuntCodeFetcher",
    "config.json",
)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("companion")


# ---------- Config ----------

def load_config() -> dict:
    if not os.path.exists(CONFIG_FILE):
        return {"api_url": "", "token": "", "require_game_running": True}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        log.warning("Failed to load config: %s", e)
        return {"api_url": "", "token": "", "require_game_running": True}
    data.setdefault("api_url", "")
    data.setdefault("token", "")
    data.setdefault("require_game_running", True)
    return data


def save_config(cfg: dict) -> None:
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# ---------- Game detection ----------

_last_game_check = 0.0
_last_game_state = False


def hunt_running() -> bool:
    """Cheap process check, cached for 2 seconds."""
    global _last_game_check, _last_game_state
    now = time.time()
    if now - _last_game_check < 2.0:
        return _last_game_state
    _last_game_check = now
    try:
        for proc in psutil.process_iter(["name"]):
            name = (proc.info.get("name") or "").lower()
            if name in HUNT_PROCESS_NAMES:
                _last_game_state = True
                return True
    except Exception:
        pass
    _last_game_state = False
    return False


# ---------- Bot client ----------

def send_code(cfg: dict, code: str) -> tuple[bool, str]:
    api_url = cfg.get("api_url", "").rstrip("/")
    token = cfg.get("token", "")
    if not api_url or not token:
        return False, "API URL or token not configured"
    try:
        resp = requests.post(
            f"{api_url}/code",
            headers={"Authorization": f"Bearer {token}"},
            json={"code": code},
            timeout=8,
        )
    except requests.RequestException as e:
        return False, f"Network error: {e}"
    if resp.status_code == 200:
        return True, "ok"
    try:
        body = resp.json()
        msg = body.get("error", resp.text)
    except Exception:
        msg = resp.text
    return False, f"HTTP {resp.status_code}: {msg}"


# ---------- Worker ----------

class Worker(threading.Thread):
    def __init__(self, app: "App") -> None:
        super().__init__(daemon=True)
        self.app = app
        self._stop = threading.Event()
        self._last_seen: Optional[str] = None

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        # Seed with current clipboard so we don't immediately re-send
        # whatever was already there when the app launched.
        try:
            self._last_seen = pyperclip.paste()
        except Exception:
            self._last_seen = None

        while not self._stop.is_set():
            try:
                current = pyperclip.paste()
            except Exception:
                current = None

            if current and current != self._last_seen:
                self._last_seen = current
                stripped = current.strip()
                if CODE_RE.match(stripped):
                    cfg = self.app.cfg
                    if cfg.get("require_game_running") and not hunt_running():
                        log.info("Skipping code %s - Hunt not running", stripped)
                        self.app.set_status(f"Игнор {stripped}: игра не запущена")
                    else:
                        ok, msg = send_code(cfg, stripped)
                        if ok:
                            log.info("Sent code %s", stripped)
                            self.app.set_status(f"Код отправлен: {stripped}")
                        else:
                            log.warning("Send failed: %s", msg)
                            self.app.set_status(f"Ошибка: {msg}")

            self._stop.wait(POLL_INTERVAL)


# ---------- Tray UI ----------

def make_icon(active: bool = True) -> Image.Image:
    img = Image.new("RGB", (64, 64), color=(20, 20, 20))
    d = ImageDraw.Draw(img)
    color = (200, 160, 60) if active else (110, 110, 110)
    d.rectangle((10, 10, 54, 54), outline=color, width=4)
    d.text((20, 22), "H", fill=color)
    return img


class App:
    def __init__(self) -> None:
        self.cfg = load_config()
        self.status_text = "Готов"
        self.icon: Optional[pystray.Icon] = None
        self.worker = Worker(self)
        self._tk_root: Optional[tk.Tk] = None

    # status shown in the tray menu
    def set_status(self, text: str) -> None:
        self.status_text = text
        if self.icon is not None:
            self.icon.update_menu()

    def _open_settings(self) -> None:
        # Tk needs to run on the main thread — we created the tray on a
        # worker thread, so spin up Tk here on its own thread loop.
        def runner():
            root = tk.Tk()
            root.title(f"{APP_NAME} — Настройки")
            root.geometry("460x230")
            root.resizable(False, False)

            ttk.Label(root, text="API URL (PUBLIC_API_URL из бота):").pack(
                anchor="w", padx=12, pady=(12, 0)
            )
            url_var = tk.StringVar(value=self.cfg.get("api_url", ""))
            ttk.Entry(root, textvariable=url_var, width=60).pack(
                fill="x", padx=12
            )

            ttk.Label(root, text="Token (выдан /link в Discord):").pack(
                anchor="w", padx=12, pady=(8, 0)
            )
            token_var = tk.StringVar(value=self.cfg.get("token", ""))
            ttk.Entry(root, textvariable=token_var, show="*", width=60).pack(
                fill="x", padx=12
            )

            require_var = tk.BooleanVar(
                value=bool(self.cfg.get("require_game_running", True))
            )
            ttk.Checkbutton(
                root,
                text="Отправлять код только когда запущен HuntGame.exe",
                variable=require_var,
            ).pack(anchor="w", padx=12, pady=(8, 0))

            def save_and_close():
                self.cfg["api_url"] = url_var.get().strip()
                self.cfg["token"] = token_var.get().strip()
                self.cfg["require_game_running"] = bool(require_var.get())
                save_config(self.cfg)
                self.set_status("Настройки сохранены")
                root.destroy()

            def test_connection():
                api_url = url_var.get().strip().rstrip("/")
                if not api_url:
                    messagebox.showerror(APP_NAME, "Укажи API URL.")
                    return
                try:
                    r = requests.get(f"{api_url}/health", timeout=5)
                    if r.status_code == 200:
                        messagebox.showinfo(APP_NAME, "Соединение работает.")
                    else:
                        messagebox.showerror(APP_NAME, f"HTTP {r.status_code}")
                except Exception as e:
                    messagebox.showerror(APP_NAME, f"Ошибка: {e}")

            btns = ttk.Frame(root)
            btns.pack(fill="x", padx=12, pady=12)
            ttk.Button(btns, text="Проверить связь", command=test_connection).pack(
                side="left"
            )
            ttk.Button(btns, text="Сохранить", command=save_and_close).pack(
                side="right"
            )

            root.mainloop()

        threading.Thread(target=runner, daemon=True).start()

    def _send_clipboard(self) -> None:
        try:
            current = pyperclip.paste().strip()
        except Exception as e:
            self.set_status(f"Ошибка чтения буфера: {e}")
            return
        if not CODE_RE.match(current):
            self.set_status(f"В буфере не код: {current[:20]}")
            return
        ok, msg = send_code(self.cfg, current)
        self.set_status(
            f"Отправлено: {current}" if ok else f"Ошибка: {msg}"
        )

    def _quit(self) -> None:
        self.worker.stop()
        if self.icon is not None:
            self.icon.stop()

    def _build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem(lambda _: self.status_text, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Отправить код из буфера", lambda _: self._send_clipboard()),
            pystray.MenuItem("Настройки…", lambda _: self._open_settings()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", lambda _: self._quit()),
        )

    def run(self) -> None:
        self.worker.start()
        self.icon = pystray.Icon(
            APP_NAME, make_icon(True), APP_NAME, self._build_menu()
        )
        self.icon.run()


def main() -> int:
    try:
        App().run()
        return 0
    except Exception as e:
        log.exception("Fatal: %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
