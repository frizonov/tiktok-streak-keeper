#!/usr/bin/env python3
"""
TikTok Streak Keeper — современный интерфейс на Edge WebView2 (pywebview)
с иконкой в трее (pystray), мгновенным переключением тем Material You (Light/Dark)
и нулевой нагрузкой в фоне.
"""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from argparse import Namespace
from datetime import date, datetime
from pathlib import Path

import pystray
import webview
from PIL import Image, ImageDraw

TASK_NAME = "TikTokStreakKeeper"
RUN_REG_KEY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run"
APP_USER_MODEL_ID = "frizonov.TikTokStreakKeeper.WebView.4"


def set_windows_app_id() -> None:
    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass


def get_work_area() -> tuple[int, int, int, int]:
    if os.name == "nt":
        try:
            class RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long),
                ]
            rect = RECT()
            ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
            return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
    return 0, 0, 1920, 1040


def configure_flyout_window(title: str = "TikTok Streak", margin: int = 14) -> None:
    """Apply DWM rounded corners, hide taskbar icon, and pin exact bottom-right corner (DPI-safe, 64-bit safe)."""
    if os.name != "nt":
        return
    try:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        user32.FindWindowW.restype = wintypes.HWND
        hwnd = user32.FindWindowW(None, title)
        if not hwnd:
            return

        # 1. DWM rounded corners (Windows 11)
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        dwmapi = ctypes.windll.dwmapi
        dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
        dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))

        # 2. Hide from taskbar & Alt-Tab (WS_EX_TOOLWINDOW, remove WS_EX_APPWINDOW)
        GWL_EXSTYLE = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_APPWINDOW = 0x00040000
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            get_long = user32.GetWindowLongPtrW
            set_long = user32.SetWindowLongPtrW
            get_long.argtypes = [wintypes.HWND, ctypes.c_int]
            get_long.restype = ctypes.c_ssize_t
            set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
            set_long.restype = ctypes.c_ssize_t
        else:
            get_long = user32.GetWindowLongW
            set_long = user32.SetWindowLongW
            get_long.argtypes = [wintypes.HWND, ctypes.c_int]
            get_long.restype = ctypes.c_long
            set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
            set_long.restype = ctypes.c_long

        ex_style = get_long(hwnd, GWL_EXSTYLE)
        new_ex = (ex_style | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        if new_ex != ex_style:
            set_long(hwnd, GWL_EXSTYLE, new_ex)

        # 3. Pin exact bottom-right corner using actual physical window size
        class RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        wa = RECT()
        user32.SystemParametersInfoW(48, 0, ctypes.byref(wa), 0)  # SPI_GETWORKAREA
        win_r = RECT()
        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
        user32.GetWindowRect.restype = wintypes.BOOL
        user32.GetWindowRect(hwnd, ctypes.byref(win_r))
        win_w = win_r.right - win_r.left
        win_h = win_r.bottom - win_r.top
        if win_w > 0 and win_h > 0:
            x = max(wa.left + margin, wa.right - win_w - margin)
            y = max(wa.top + margin, wa.bottom - win_h - margin)
            SWP_NOSIZE = 0x0001
            SWP_NOACTIVATE = 0x0010
            SWP_FRAMECHANGED = 0x0020
            HWND_TOPMOST = ctypes.c_void_p(-1)
            user32.SetWindowPos.argtypes = [
                wintypes.HWND, wintypes.HWND,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                ctypes.c_uint,
            ]
            user32.SetWindowPos.restype = wintypes.BOOL
            user32.SetWindowPos(hwnd, HWND_TOPMOST, x, y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED)
    except Exception:
        pass


def apply_dwm_rounded_corners(title: str = "TikTok Streak") -> None:
    configure_flyout_window(title)


def create_tray_flame_icon(status: str = "done") -> Image.Image:
    s = 64
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if status == "done":
        bg, ring, outer, inner = (23, 39, 32, 255), (140, 224, 179, 255), (255, 138, 155, 255), (255, 210, 205, 255)
    elif status == "working":
        bg, ring, outer, inner = (40, 32, 16, 255), (245, 180, 0, 255), (255, 200, 80, 255), (255, 240, 180, 255)
    else:
        bg, ring, outer, inner = (33, 31, 38, 255), (147, 143, 153, 255), (184, 178, 190, 255), (230, 225, 229, 255)

    d.ellipse([2, 2, s - 3, s - 3], fill=bg, outline=ring, width=4)
    d.polygon([(32, 12), (44, 29), (46, 39), (40, 49), (32, 52), (24, 49), (18, 39), (20, 29)], fill=outer)
    d.ellipse([20, 29, 44, 51], fill=outer)
    d.ellipse([26, 36, 38, 50], fill=inner)
    return img


def ensure_app_ico(log_dir: Path) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    ico_path = log_dir / "app_icon_v2.ico"
    try:
        base = create_tray_flame_icon("done")
        base.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    except Exception:
        pass
    return ico_path


def is_autostart_enabled() -> bool:
    if os.name != "nt":
        return False
    r = subprocess.run(
        ["reg", "query", RUN_REG_KEY, "/v", TASK_NAME],
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return r.returncode == 0


def is_profile_logged_in(core) -> bool:
    d = core.PROFILE_DIR
    return d.exists() and any(d.iterdir())


def _friend_custom_msg(fr: dict) -> str:
    msgs = fr.get("messages")
    if isinstance(msgs, list) and msgs:
        return " | ".join(str(m) for m in msgs if str(m).strip())
    msg = fr.get("message")
    if isinstance(msg, str) and msg.strip():
        return msg.strip()
    return ""


def get_friend_view_models(core) -> tuple[dict, dict, list[dict]]:
    cfg = core.load_config(required=False)
    state = core.load_state()
    today = date.today().isoformat()
    last_sent = state.get("last_sent", {})
    chats_cache = state.get("chats", {})

    items: list[dict] = []
    for fr in cfg.get("friends", []):
        u = core.norm_username(fr.get("username", ""))
        if not u:
            continue
        c = chats_cache.get(u, {})
        is_fresh = c.get("updated_date") == today
        sent_me = (last_sent.get(u) == today) or (is_fresh and bool(c.get("sent_by_me_today")))
        sent_peer = is_fresh and bool(c.get("sent_by_peer_today"))
        both_today = sent_me and sent_peer

        if both_today:
            status_text = "Горят оба"
        elif sent_me:
            status_text = "Отправлено · ждём"
        elif sent_peer:
            status_text = "Ждёт ответа"
        else:
            status_text = "Ждёт отправки"

        items.append({
            "username": u,
            "nickname": c.get("nickname") or u,
            "sent_me": sent_me,
            "sent_peer": sent_peer,
            "both_today": both_today,
            "streak_num": c.get("streak_num"),
            "last_msg_ts": int(c.get("last_msg_ts") or 0),
            "chat_idx": int(c.get("idx") if c.get("idx") is not None else 999),
            "status_text": status_text,
            "custom_msg": _friend_custom_msg(fr),
        })
    return cfg, state, items


def sort_friend_items(items: list[dict], sort_mode: str) -> list[dict]:
    if sort_mode == "По серии":
        return sorted(items, key=lambda it: (-(it["streak_num"] or 0), it["nickname"].lower()))
    if sort_mode == "По имени":
        return sorted(items, key=lambda it: (it["nickname"].lower(), it["username"]))
    if sort_mode == "Не горят":
        return sorted(items, key=lambda it: (1 if it["both_today"] else 0, -(it["streak_num"] or 0), it["nickname"].lower()))
    return sorted(items, key=lambda it: (it["chat_idx"], -it["last_msg_ts"]))


class _JsApi:
    """Minimal RPC proxy passed to pywebview so it never recurses into window.native."""

    def __init__(self, app: "StreakWebApp") -> None:
        self._app = app

    def init_state(self) -> None:
        self._app.init_state()

    def set_theme(self, theme: str) -> None:
        self._app.set_theme(theme)

    def set_sort(self, mode: str) -> None:
        self._app.set_sort(mode)

    def add_friend(self, raw: str) -> None:
        self._app.add_friend(raw)

    def remove_friend(self, username: str) -> None:
        self._app.remove_friend(username)

    def save_friend_message(self, username: str, msg: str) -> None:
        self._app.save_friend_message(username, msg)

    def save_streak_num(self, username: str, num: int) -> None:
        self._app.save_streak_num(username, num)

    def save_send_time(self, value: str) -> None:
        self._app.save_send_time(value)

    def toggle_autostart(self) -> None:
        self._app.toggle_autostart()

    def trigger_login(self) -> None:
        self._app.trigger_login()

    def trigger_scan_quiet(self) -> None:
        self._app.trigger_scan_quiet()

    def trigger_scan_modal(self) -> None:
        self._app.trigger_scan_modal()

    def trigger_send(self) -> None:
        self._app.trigger_send()

    def trigger_send_only(self, username: str) -> None:
        self._app.trigger_send_only(username)

    def open_log(self) -> None:
        self._app.open_log()

    def open_update(self) -> None:
        self._app.open_update()

    def hide_window(self) -> None:
        self._app.hide_window()

    def quit_app(self) -> None:
        self._app.quit_app()


class StreakWebApp:
    WIDTH = 448
    HEIGHT = 636

    def __init__(self, core, start_visible: bool = False):
        set_windows_app_id()
        self.core = core
        self.show_signal_path: Path = core.ROOT / ".show_gui"
        self.busy_text = ""
        self._busy_lock = threading.Lock()
        self._stopping = False
        self._visible = bool(start_visible)
        self.window = None
        self.tray_icon = None
        self._update_info: dict = {
            "checked": False,
            "current": getattr(core, "APP_VERSION", "4.1.0"),
            "latest": getattr(core, "APP_VERSION", "4.1.0"),
            "has_update": False,
            "url": getattr(core, "GITHUB_RELEASES_URL", "https://github.com/frizonov/tiktok-streak-keeper/releases/latest"),
        }
        ensure_app_ico(core.LOG_DIR)

    # ---- Config helper ----
    def _save_cfg(self, cfg: dict) -> None:
        with self.core.CONFIG_PATH.open("w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)

    def _build_ui_state(self) -> dict:
        cfg, _, items = get_friend_view_models(self.core)
        sort_mode = cfg.get("sort_by", "Недавние")
        if sort_mode not in ("Недавние", "По серии", "По имени", "Не горят"):
            sort_mode = "Недавние"
        sorted_items = sort_friend_items(items, sort_mode)
        default_msgs = cfg.get("default_messages") or ["🔥"]
        default_preview = " | ".join(str(m) for m in default_msgs if str(m).strip()) or "🔥"
        theme = str(cfg.get("theme", "dark")).lower()
        if theme not in ("dark", "light"):
            theme = "dark"
        return {
            "theme": theme,
            "logged_in": is_profile_logged_in(self.core),
            "busy_text": self.busy_text,
            "total": len(items),
            "done_cnt": sum(1 for i in items if i["sent_me"]),
            "lit_cnt": sum(1 for i in items if i["both_today"]),
            "send_time": cfg.get("send_time", "12:00"),
            "sort_by": sort_mode,
            "autostart": is_autostart_enabled(),
            "default_msg": default_preview,
            "version": getattr(self.core, "APP_VERSION", "4.1.0"),
            "update": self._update_info,
            "items": sorted_items,
        }

    def push_state(self) -> None:
        st = self._build_ui_state()
        self.update_tray(st)
        if self.window is not None:
            try:
                payload = json.dumps(st, ensure_ascii=False)
                self.window.evaluate_js(f"window.renderState && window.renderState({payload})")
            except Exception:
                pass

    # ---- JS API methods ----
    def init_state(self) -> None:
        self.push_state()

    def set_theme(self, theme: str) -> None:
        t = "light" if str(theme).lower() == "light" else "dark"
        cfg = self.core.load_config(required=False)
        cfg["theme"] = t
        self._save_cfg(cfg)

    def set_sort(self, mode: str) -> None:
        cfg = self.core.load_config(required=False)
        cfg["sort_by"] = mode
        self._save_cfg(cfg)
        self.push_state()

    def add_friend(self, raw: str) -> None:
        parts = [p.strip() for p in str(raw).replace(",", " ").split() if p.strip()]
        if not parts:
            return
        cfg = self.core.load_config(required=False)
        friends = cfg.setdefault("friends", [])
        existing = {self.core.norm_username(f.get("username", "")) for f in friends}
        changed = False
        for p in parts:
            u = self.core.norm_username(p)
            if u and u not in existing:
                friends.append({"username": u})
                existing.add(u)
                changed = True
        if changed:
            self._save_cfg(cfg)
        self.push_state()

    def remove_friend(self, username: str) -> None:
        u = self.core.norm_username(username)
        cfg = self.core.load_config(required=False)
        cfg["friends"] = [f for f in cfg.get("friends", []) if self.core.norm_username(f.get("username", "")) != u]
        self._save_cfg(cfg)
        self.push_state()

    def save_friend_message(self, username: str, raw_text: str) -> None:
        u = self.core.norm_username(username)
        text = str(raw_text).strip()
        cfg = self.core.load_config(required=False)
        for fr in cfg.get("friends", []):
            if self.core.norm_username(fr.get("username", "")) == u:
                fr.pop("message", None)
                fr.pop("messages", None)
                if text:
                    parts = [p.strip() for p in text.split("|") if p.strip()]
                    if len(parts) > 1:
                        fr["messages"] = parts
                    elif parts:
                        fr["message"] = parts[0]
                break
        self._save_cfg(cfg)
        self.push_state()

    def save_streak_num(self, username: str, num: int) -> None:
        u = self.core.norm_username(username)
        st = self.core.load_state()
        entry = st.setdefault("chats", {}).setdefault(u, {"username": u})
        entry["streak_num"] = int(num)
        entry["streak_num_date"] = date.today().isoformat()
        self.core.save_state(st)
        self.push_state()

    def save_send_time(self, raw: str) -> None:
        try:
            t = datetime.strptime(str(raw).strip(), "%H:%M").time()
            val = f"{t.hour:02d}:{t.minute:02d}"
        except Exception:
            self.push_state()
            return
        cfg = self.core.load_config(required=False)
        if cfg.get("send_time") != val:
            cfg["send_time"] = val
            self._save_cfg(cfg)
        self.push_state()

    def toggle_autostart(self) -> None:
        if os.name != "nt":
            return
        try:
            if is_autostart_enabled():
                subprocess.run(
                    ["reg", "delete", RUN_REG_KEY, "/v", TASK_NAME, "/f"],
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                exe = str(pyw if pyw.exists() else sys.executable)
                script = str(self.core.ROOT / "streak.py")
                cmd = f'"{exe}" "{script}" daemon'
                subprocess.run(
                    ["reg", "add", RUN_REG_KEY, "/v", TASK_NAME, "/t", "REG_SZ", "/d", cmd, "/f"],
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except Exception:
            pass
        self.push_state()

    def open_log(self) -> None:
        log_path = self.core.LOG_DIR / "streak.log"
        if log_path.exists() and os.name == "nt":
            os.startfile(log_path)  # type: ignore[attr-defined]

    def open_update(self) -> None:
        import webbrowser
        url = str(self._update_info.get("url") or "https://github.com/frizonov/tiktok-streak-keeper/releases/latest")
        webbrowser.open(url)

    def _check_updates_bg(self) -> None:
        try:
            fn = getattr(self.core, "check_github_update", None)
            if callable(fn):
                self._update_info = fn()
                self.push_state()
        except Exception:
            pass

    def hide_window(self) -> None:
        self._visible = False
        if self.window is not None:
            try:
                self.window.hide()
            except Exception:
                pass

    def _pin_to_tray(self) -> None:
        if self.window is None:
            return
        configure_flyout_window("TikTok Streak", margin=14)

    def show_window(self) -> None:
        self._visible = True
        if self.window is not None:
            try:
                self.window.show()
                self._pin_to_tray()
                self.push_state()
            except Exception as e:
                self.core.log.warning("show_window error: %s", e)

    def toggle_window(self) -> None:
        if self._visible:
            self.hide_window()
        else:
            self.show_window()

    def quit_app(self) -> None:
        self._stopping = True
        try:
            if self.tray_icon is not None:
                self.tray_icon.stop()
        except Exception:
            pass
        try:
            if self.window is not None:
                self.window.destroy()
        except Exception:
            pass
        os._exit(0)

    # ---- Background actions ----
    def _run_bg(self, label: str, fn) -> None:
        if not self._busy_lock.acquire(blocking=False):
            return
        self.busy_text = label
        self.push_state()

        def worker():
            try:
                fn()
            except Exception as e:
                self.core.log.exception("Ошибка фоновой задачи: %s", e)
            finally:
                self.busy_text = ""
                self._busy_lock.release()
                self.push_state()

        threading.Thread(target=worker, daemon=True).start()

    def trigger_login(self) -> None:
        self._run_bg("Вход в TikTok...", lambda: self.core.cmd_login(Namespace()))

    def trigger_scan_quiet(self) -> None:
        self._run_bg("Сверка чатов...", lambda: self.core.scan_streaks())

    def trigger_scan_modal(self) -> None:
        def do_scan():
            chats = self.core.scan_streaks()
            if chats:
                cfg = self.core.load_config(required=False)
                cur = {self.core.norm_username(f.get("username", "")) for f in cfg.get("friends", [])}
                added = False
                for c in chats:
                    u = self.core.norm_username(c.get("username", ""))
                    if u and c.get("has_streak_interaction") and u not in cur:
                        cfg.setdefault("friends", []).append({"username": u})
                        cur.add(u)
                        added = True
                if added:
                    self._save_cfg(cfg)
        self._run_bg("Поиск огоньков...", do_scan)

    def trigger_send(self) -> None:
        self._run_bg(
            "Отправка...",
            lambda: self.core.cmd_run(Namespace(force=True, dry_run=False, only=None, respect_chat_history=True)),
        )

    def trigger_send_only(self, username: str) -> None:
        u = self.core.norm_username(username)
        self._run_bg(
            f"Шлю @{u}...",
            lambda: self.core.cmd_run(Namespace(force=True, dry_run=False, only=[u], respect_chat_history=False)),
        )

    # ---- Tray ----
    def update_tray(self, st: dict | None = None) -> None:
        if not self.tray_icon:
            return
        try:
            if st is None:
                st = self._build_ui_state()
            if st["busy_text"]:
                status = "working"
            elif st["total"] > 0 and st["done_cnt"] == st["total"]:
                status = "done"
            else:
                status = "pending"
            self.tray_icon.icon = create_tray_flame_icon(status)
            self.tray_icon.title = f"TikTok Streak: {st['done_cnt']}/{st['total']} (горят: {st['lit_cnt']})"[:127]
        except Exception:
            pass

    def _start_tray(self) -> None:
        menu = pystray.Menu(
            pystray.MenuItem("Открыть TikTok Streak", lambda icon, item: self.toggle_window(), default=True),
            pystray.MenuItem("Отправить сейчас", lambda icon, item: self.trigger_send()),
            pystray.MenuItem("Сверить чаты", lambda icon, item: self.trigger_scan_quiet()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Открыть лог", lambda icon, item: self.open_log()),
            pystray.MenuItem("Выход", lambda icon, item: self.quit_app()),
        )
        self.tray_icon = pystray.Icon(
            "TikTokStreakKeeper",
            create_tray_flame_icon("pending"),
            "TikTok Streak",
            menu=menu,
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    # ---- Daemon loop ----
    def _daemon_loop(self) -> None:
        while not self._stopping:
            # Проверка сигнала .show_gui (повторный запуск)
            try:
                if self.show_signal_path.exists():
                    self.show_signal_path.unlink(missing_ok=True)
                    self.show_window()
            except Exception:
                pass

            # Ежедневная авто-отправка
            try:
                cfg = self.core.load_config(required=False)
                st = self.core.load_state()
                today = date.today().isoformat()
                send_t = self.core.parse_time(cfg.get("send_time", "12:00"))
                now_t = datetime.now().time()
                friends = [self.core.norm_username(f.get("username", "")) for f in cfg.get("friends", [])]
                friends = [u for u in friends if u]
                need = any(st.get("last_sent", {}).get(u) != today for u in friends)
                if friends and need and now_t >= send_t and not self._busy_lock.locked():
                    self.trigger_send()
            except Exception as e:
                self.core.log.debug("Daemon tick error: %s", e)

            time.sleep(2.0)

    def run(self) -> int:
        self._start_tray()
        threading.Thread(target=self._daemon_loop, daemon=True).start()
        threading.Thread(target=self._check_updates_bg, daemon=True).start()

        cfg = self.core.load_config(required=False)
        theme = str(cfg.get("theme", "dark")).lower()
        bg_hex = "#fbf8f7" if theme == "light" else "#141218"
        _, _, wa_right, wa_bottom = get_work_area()
        x = max(12, wa_right - self.WIDTH - 14)
        y = max(12, wa_bottom - self.HEIGHT - 14)

        base_dir = Path(getattr(sys, "_MEIPASS", self.core.ROOT))
        ui_path = base_dir / "ui.html"
        if not ui_path.exists():
            ui_path = self.core.ROOT / "ui.html"
        self.window = webview.create_window(
            "TikTok Streak",
            url=ui_path.as_uri(),
            width=self.WIDTH,
            height=self.HEIGHT,
            x=x,
            y=y,
            frameless=True,
            easy_drag=False,
            on_top=True,
            resizable=False,
            hidden=not self._visible,
            js_api=_JsApi(self),
            background_color=bg_hex,
        )

        def on_shown():
            self._pin_to_tray()
            self.push_state()

        self.window.events.shown += on_shown
        self.window.events.closing += lambda: (self.hide_window() or False)

        webview.start(gui="edgechromium", debug=False)
        return 0


def run_tray_app(core, start_visible: bool = False) -> int:
    app = StreakWebApp(core, start_visible=start_visible)
    return app.run()


def run_daemon_with_tray(core, open_window: bool = False) -> int:
    try:
        core.DAEMON_PID_PATH.write_text(str(os.getpid()), encoding="utf-8")
    except Exception:
        pass
    core.log.info("Фоновый сервис TikTok Streak Keeper (WebView2) запущен (PID %d)", os.getpid())
    return run_tray_app(core, start_visible=open_window)


def launch_gui_or_signal_tray(core) -> int:
    if core.DAEMON_PID_PATH.exists():
        try:
            pid = int(core.DAEMON_PID_PATH.read_text(encoding="utf-8").strip())
            if core.is_pid_alive(pid):
                (core.ROOT / ".show_gui").write_text("1", encoding="utf-8")
                return 0
        except Exception:
            pass
    return run_daemon_with_tray(core, open_window=True)
