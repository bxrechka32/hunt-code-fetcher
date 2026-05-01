"""
Hunt Lobby Code Fetcher - Companion App (OCR ONLY)
Читает код лобби ПРЯМО С ЭКРАНА через Tesseract OCR.
Буфер обмена НЕ используется.
"""

import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path
from threading import Thread, Event

import numpy as np
from PIL import Image, ImageGrab, ImageEnhance, ImageDraw

# ─── Tesseract ───────────────────────────────────────
try:
    import pytesseract
except ImportError:
    print("[FATAL] pytesseract не установлен. pip install pytesseract")
    sys.exit(1)

# ─── HTTP ────────────────────────────────────────────
try:
    import aiohttp
except ImportError:
    print("[FATAL] aiohttp не установлен. pip install aiohttp")
    sys.exit(1)

# ─── TRAY ────────────────────────────────────────────
try:
    import pystray
    from pystray import Menu, MenuItem
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False
    print("[!] pystray не установлен. pip install pystray")

# ─── КОНСТАНТЫ ───────────────────────────────────────
CONFIG_PATH = Path.home() / ".hunt_code_fetcher_config.json"
REGEX_CODE = re.compile(r"\b\d{4,8}\b")

DEFAULT_CONFIG = {
    "api_url": "http://127.0.0.1:8765",
    "token": "",
    "interval": 1.0,
    "only_when_hunt": True,
    "debug": False,
    "region_mode": "auto",
    "custom_region": {"x1": 1400, "y1": 50, "x2": 1850, "y2": 150}
}


# ─── КОНФИГ ──────────────────────────────────────────

def load_config():
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
            for key, value in DEFAULT_CONFIG.items():
                if key not in config:
                    config[key] = value
            return config
        except:
            pass
    save_config(DEFAULT_CONFIG)
    return DEFAULT_CONFIG.copy()


def save_config(config):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


# ─── РЕГИОН ЭКРАНА ───────────────────────────────────

def get_screen_region(display_width, display_height, mode="auto"):
    return None  # None = весь экран

# ─── HUNT ПРОВЕРКА ───────────────────────────────────

def is_hunt_running():
    """Проверяет что HuntGame.exe запущен И его окно РАЗВЁРНУТО и В ФОКУСЕ."""
    try:
        import subprocess
        
        # 1. Процесс запущен?
        output = subprocess.check_output(
            'tasklist /FI "IMAGENAME eq HuntGame.exe"',
            shell=True, text=True
        )
        if "HuntGame.exe" not in output:
            return False
        
        # 2. Окно Hunt в фокусе и не свёрнуто?
        import pygetwindow as gw
        
        # Получаем все окна Hunt
        hunt_windows = [w for w in gw.getAllWindows() if "Hunt" in w.title]
        if not hunt_windows:
            return False
        
        hunt_window = hunt_windows[0]
        
        # Проверяем что окно НЕ свёрнуто
        if hunt_window.isMinimized:
            return False
        
        # Проверяем что окно в фокусе (активное)
        active = gw.getActiveWindow()
        if active is None:
            return False
        
        # Активное окно должно быть окном Hunt
        return "Hunt" in active.title
        
    except Exception as e:
        print(f"[DEBUG] is_hunt_running error: {e}")
        return False
    """Проверяет что HuntGame.exe запущен И окно в фокусе."""
    try:
        import subprocess
        # Проверка процесса
        output = subprocess.check_output(
            'tasklist /FI "IMAGENAME eq HuntGame.exe"',
            shell=True, text=True
        )
        if "HuntGame.exe" not in output:
            return False
        
        # Проверка что окно активно (на переднем плане)
        try:
            import ctypes
            from ctypes import wintypes
            
            user32 = ctypes.windll.user32
            
            # Получаем хендл активного окна
            hwnd = user32.GetForegroundWindow()
            length = user32.GetWindowTextLengthW(hwnd)
            buff = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buff, length + 1)
            window_title = buff.value
            
            # Проверяем что в заголовке окна есть "Hunt"
            return "Hunt" in window_title
        except:
            # Если не удалось проверить окно - разрешаем (на всякий случай)
            return True
    except:
        return False

# ─── OCR ─────────────────────────────────────────────


def extract_codes_from_image(image, debug=False):
    """Обработка как в прошлый раз + поиск Код лобби: XXXXXX"""
    
    img = image.convert("L")
    
    # Увеличиваем
    w, h = img.size
    img = img.resize((w * 2, h * 2), Image.LANCZOS)
    
    # Простая бинаризация (как тогда)
    img_array = np.array(img)
    threshold = 140
    img_bin = np.where(img_array > threshold, 255, 0).astype(np.uint8)
    
    if np.sum(img_bin < 128) > img_bin.size * 0.5:
        img_bin = 255 - img_bin
    
    img = Image.fromarray(img_bin)
    
    if debug:
        debug_path = Path.home() / "hunt_ocr_debug.png"
        img.save(debug_path)
        print(f"[DEBUG] Скриншот сохранён: {debug_path}")
    
    # OCR
    try:
        text = pytesseract.image_to_string(img, lang="rus+eng", config="--psm 6")
    except:
        text = pytesseract.image_to_string(img, config="--psm 6")
    
    if debug:
        print(f"[DEBUG] Текст OCR:\n{text[:300]}")
    
    # Ищем "Код лобби: XXXXXX"
    match = re.search(r'Код\s*лобби\s*:?\s*(\d{6})', text, re.IGNORECASE)
    if match:
        code = match.group(1)
        if debug:
            print(f"[DEBUG] ✅ Найден код: {code}")
        return [code]
    
    # Запасной: 6 цифр рядом с "код"
    for line in text.split('\n'):
        if 'код' in line.lower():
            codes = re.findall(r'\b\d{6}\b', line)
            if codes:
                if debug:
                    print(f"[DEBUG] ✅ Код в строке: {codes[0]}")
                return [codes[0]]
    
    # Последний шанс: любые 6 цифр (если мало)
    all_6 = re.findall(r'\b\d{6}\b', text)
    if len(all_6) <= 3:
        if debug:
            print(f"[DEBUG] 6-значные числа: {all_6}")
        return all_6[:1]
    
    if debug:
        print("[DEBUG] ❌ Код не найден")
    return []
# ─── API ─────────────────────────────────────────────

class APIClient:
    def __init__(self, api_url, token):
        self.api_url = api_url.rstrip("/")
        self.token = token
        self.session = None

    async def _ensure_session(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()

    async def send_code(self, code):
        await self._ensure_session()
        try:
            async with self.session.post(
                f"{self.api_url}/code",
                json={"code": code},
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                if resp.status == 200:
                    return True, "OK"
                elif resp.status == 401:
                    return False, "Неверный токен"
                elif resp.status == 404:
                    return False, "Не в лобби"
                else:
                    body = await resp.text()
                    return False, f"Ошибка {resp.status}: {body[:100]}"
        except aiohttp.ClientConnectorError:
            return False, "Сервер недоступен"
        except asyncio.TimeoutError:
            return False, "Таймаут"
        except Exception as e:
            return False, str(e)[:100]

    async def health_check(self):
        await self._ensure_session()
        try:
            async with self.session.get(
                f"{self.api_url}/health",
                timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                return resp.status == 200
        except:
            return False

    async def close(self):
        if self.session:
            await self.session.close()
            self.session = None


# ─── НАБЛЮДАТЕЛЬ ─────────────────────────────────────

class OCRWatcher:
    def __init__(self, config):
        self.config = config
        self.api = APIClient(config["api_url"], config["token"])
        self.last_code = None
        self.last_sent_time = 0
        self.stop_event = Event()
        self.status_callback = None

    def set_status_callback(self, callback):
        self.status_callback = callback

    def update_status(self, text):
        if self.status_callback:
            self.status_callback(text)
        print(f"[STATUS] {text}")

    async def run(self):
        self.update_status("Запуск...")
        cooldown = 3.0

        while not self.stop_event.is_set():
            try:
                if self.config.get("only_when_hunt", True):
                    if not is_hunt_running():
                        self.update_status("Ожидание Hunt...")
                        await asyncio.sleep(2)
                        continue

                self.update_status("Сканирование экрана...")

                display_w = ImageGrab.grab().width
                display_h = ImageGrab.grab().height

                region = get_screen_region(
                    display_w, display_h,
                    self.config.get("region_mode", "auto")
                )

                if self.config.get("region_mode") == "custom":
                    cr = self.config["custom_region"]
                    region = (cr["x1"], cr["y1"], cr["x2"], cr["y2"])

                screenshot = ImageGrab.grab(bbox=region)
                codes = extract_codes_from_image(
                    screenshot,
                    debug=self.config.get("debug", False)
                )

                if codes:
                    code = codes[0]
                    now = time.time()
                    if code == self.last_code and (now - self.last_sent_time) < cooldown:
                        self.update_status(f"Код {code} (дубль)")
                    else:
                        self.update_status(f"Код {code} → отправка...")
                        success, msg = await self.api.send_code(code)
                        if success:
                            self.last_code = code
                            self.last_sent_time = now
                            self.update_status(f"✅ Код {code} отправлен!")
                        else:
                            self.update_status(f"❌ {msg}")
                else:
                    self.update_status("Код не найден")

            except Exception as e:
                self.update_status(f"Ошибка: {str(e)[:50]}")

            interval = self.config.get("interval", 1.0)
            await asyncio.sleep(interval)

        await self.api.close()

    def stop(self):
        self.stop_event.set()


# ─── ОКНО НАСТРОЕК ───────────────────────────────────

def open_settings_window(config, tray_icon=None):
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        print("[!] tkinter не найден")
        return

    win = tk.Tk()
    win.title("Hunt Code Fetcher — Настройки")
    win.geometry("460x460")
    win.resizable(False, False)
    win.configure(bg="#1a1a1a")

    tk.Label(win, text="⚜️ Настройки Hunt Code Fetcher",
             font=("Segoe UI", 14, "bold"), fg="#8b0000", bg="#1a1a1a").pack(pady=15)

    frame = tk.Frame(win, bg="#1a1a1a")
    frame.pack(padx=20, fill="x")

    tk.Label(frame, text="API URL сервера:", fg="#e0e0e0", bg="#1a1a1a").pack(anchor="w")
    url_var = tk.StringVar(value=config.get("api_url", ""))
    tk.Entry(frame, textvariable=url_var, font=("Consolas", 10),
             bg="#2d2d2d", fg="white").pack(fill="x", pady=(2, 10))

    tk.Label(frame, text="Токен:", fg="#e0e0e0", bg="#1a1a1a").pack(anchor="w")
    token_var = tk.StringVar(value=config.get("token", ""))
    tk.Entry(frame, textvariable=token_var, font=("Consolas", 10),
             bg="#2d2d2d", fg="white", show="*").pack(fill="x", pady=(2, 10))

    tk.Label(frame, text="Интервал проверки (сек):", fg="#e0e0e0", bg="#1a1a1a").pack(anchor="w")
    interval_var = tk.DoubleVar(value=config.get("interval", 1.0))
    tk.Scale(frame, from_=0.5, to=5.0, resolution=0.1, orient="horizontal",
             variable=interval_var, bg="#1a1a1a", fg="#e0e0e0",
             troughcolor="#2d2d2d").pack(fill="x", pady=(2, 10))

    tk.Label(frame, text="Формат экрана:", fg="#e0e0e0", bg="#1a1a1a").pack(anchor="w")
    region_var = tk.StringVar(value=config.get("region_mode", "auto"))
    ttk.Combobox(frame, textvariable=region_var,
                 values=["auto", "16:9", "4:3", "custom"]).pack(fill="x", pady=(2, 5))

    hunt_var = tk.BooleanVar(value=config.get("only_when_hunt", True))
    tk.Checkbutton(frame, text="Только когда HuntGame.exe запущен",
                   variable=hunt_var, bg="#1a1a1a", fg="#e0e0e0",
                   selectcolor="#1a1a1a").pack(anchor="w", pady=(5, 5))

    debug_var = tk.BooleanVar(value=config.get("debug", False))
    tk.Checkbutton(frame, text="Режим отладки (сохранять скриншоты)",
                   variable=debug_var, bg="#1a1a1a", fg="#e0e0e0",
                   selectcolor="#1a1a1a").pack(anchor="w", pady=(5, 10))

    status_label = tk.Label(frame, text="", fg="#888888", bg="#1a1a1a")
    status_label.pack(pady=5)

    async def test_connection():
        api = APIClient(url_var.get(), token_var.get())
        ok = await api.health_check()
        await api.close()
        if ok:
            status_label.config(text="✅ Связь с сервером есть!", fg="green")
        else:
            status_label.config(text="❌ Сервер недоступен", fg="red")

    def on_test():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(test_connection())

    def on_save():
        config["api_url"] = url_var.get()
        config["token"] = token_var.get()
        config["interval"] = interval_var.get()
        config["region_mode"] = region_var.get()
        config["only_when_hunt"] = hunt_var.get()
        config["debug"] = debug_var.get()
        save_config(config)
        status_label.config(text="✅ Настройки сохранены!", fg="green")

    btn_frame = tk.Frame(win, bg="#1a1a1a")
    btn_frame.pack(pady=15)

    tk.Button(btn_frame, text="Проверить связь", command=on_test,
              bg="#2d2d2d", fg="#e0e0e0", padx=15, pady=5).pack(side="left", padx=5)
    tk.Button(btn_frame, text="💾 Сохранить", command=on_save,
              bg="#8b0000", fg="white", padx=20, pady=5).pack(side="left", padx=5)

    win.mainloop()


# ─── TRAY ────────────────────────────────────────────

def create_tray_icon(watcher, config):
    if not TRAY_AVAILABLE:
        return None

    icon_img = Image.new("RGBA", (64, 64), (139, 0, 0, 255))
    draw = ImageDraw.Draw(icon_img)
    draw.rectangle([18, 14, 22, 50], fill="white")
    draw.rectangle([42, 14, 46, 50], fill="white")
    draw.rectangle([22, 28, 42, 36], fill="white")

    def on_open_settings():
        Thread(target=open_settings_window, args=(config, None), daemon=True).start()

    def on_exit():
        watcher.stop()
        os._exit(0)

    try:
        icon = pystray.Icon(
            "hunt_fetcher",
            icon_img,
            "Hunt Code Fetcher",
            menu=Menu(
                MenuItem("⚙️ Настройки", lambda: on_open_settings(), default=True),
                MenuItem("—", None),
                MenuItem("❌ Выход", lambda: on_exit())
            )
        )

        def update_tooltip(text):
            icon.title = f"Hunt Code Fetcher\n{text}"

        watcher.set_status_callback(update_tooltip)
        return icon
    except Exception as e:
        print(f"[!] Ошибка иконки: {e}")
        return None


# ─── MAIN ────────────────────────────────────────────

async def main():
    print("⚜️  Hunt Code Fetcher v2.0 (OCR)")
    print("   Чтение кода с экрана через Tesseract")
    print()

    config = load_config()

    # Проверка Tesseract
    # Всегда указываем путь явно
    for p in [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]:
        if os.path.exists(p):
            pytesseract.pytesseract.tesseract_cmd = p
            print(f"[OK] Tesseract: {p}")
            break
    else:
        print("[FATAL] Установи Tesseract OCR!")
        input("Нажми Enter...")
        sys.exit(1)

    watcher = OCRWatcher(config)
    tray_icon = create_tray_icon(watcher, config)

    if tray_icon:
        tray_thread = Thread(target=tray_icon.run, daemon=True)
        tray_thread.start()
        print("[OK] Иконка в трее")
    else:
        print("[!] Консольный режим. Ctrl+C для выхода.")

    try:
        await watcher.run()
    except KeyboardInterrupt:
        print("\n[EXIT] Выход...")
    finally:
        if tray_icon:
            tray_icon.stop()
        await watcher.api.close()


if __name__ == "__main__":
    asyncio.run(main())