"""
Минималистичный тёмный трей-флайаут (в стиле Zapret Menu) + иконка в системном трее
для TikTok Streak Keeper.

- Открывается в правом нижнем углу над системным треем по клику на иконку,
  не висит в панели задач и сворачивается при клике мимо окна или по Esc.
- Цвета огоньков повторяют мобильный TikTok:
  * не горит сегодня с обеих сторон -> серый;
  * горит (оба написали) -> 200+ фиолетовый, 100–199 розовый, 30–99 красный, <30 оранжевый.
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

import customtkinter as ctk
import pystray
from PIL import Image, ImageDraw, ImageTk

TASK_NAME = "TikTokStreakKeeper"
RUN_REG_KEY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run"
APP_USER_MODEL_ID = "frizonov.TikTokStreakKeeper.Flyout.3"

# Палитра 1:1 как в ZapretMenu.cs
BG_ROOT = "#111116"
BORDER_ROOT = "#262630"
BG_CARD = "#18181F"
BG_CARD_HOVER = "#22222C"
BORDER_CARD = "#22222B"
BG_BEST = "#132A20"
BORDER_BEST = "#1F5139"
BG_BTN_SEC = "#1C1C24"
BG_BTN_SEC_HOVER = "#282833"
TEXT_MAIN = "#FAFAFA"
TEXT_ROW = "#E4E4E7"
TEXT_MUTED = "#8E8E99"
TEXT_DIM = "#71717A"
ACCENT_GREEN = "#22C55E"
ACCENT_GREEN_HOVER = "#16A34A"
ACCENT_GREEN_TEXT = "#4ADE80"
ACCENT_AMBER = "#F59E0B"
ACCENT_RED = "#EF4444"


def set_windows_app_id() -> None:
    if os.name == "nt":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass


def get_work_area() -> tuple[int, int, int, int]:
    """Возвращает (left, top, right, bottom) рабочей области экрана без панели задач."""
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
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                return (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:
            pass
    return (0, 0, 1920, 1040)


# --------------------------------------------------------------------------- #
# Палитра огоньков по уровням серии (1:1 как в мобильном TikTok)
# --------------------------------------------------------------------------- #
def get_streak_tier_palette(
    lit_today: bool, streak_num: int | None
) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int], tuple[int, int, int, int], str]:
    if not lit_today:
        return (
            (113, 113, 122, 255),
            (161, 161, 170, 255),
            (212, 212, 216, 255),
            "#71717A",
        )

    n = streak_num or 0
    if n >= 200:
        return (
            (157, 78, 221, 255),
            (212, 132, 255, 255),
            (248, 225, 255, 255),
            "#C77DFF",
        )
    if n >= 100:
        return (
            (255, 38, 137, 255),
            (255, 118, 190, 255),
            (255, 228, 244, 255),
            "#FF4DA6",
        )
    if n >= 30:
        return (
            (255, 59, 92, 255),
            (255, 138, 101, 255),
            (255, 238, 225, 255),
            "#FF5E78",
        )
    return (
        (255, 98, 36, 255),
        (255, 195, 18, 255),
        (255, 246, 210, 255),
        "#FF8F3D",
    )


def _draw_flame_rgba(
    size: int = 128,
    bg_color: tuple[int, int, int, int] | None = None,
    ring_color: tuple[int, int, int, int] | None = None,
    outer_color: tuple[int, int, int, int] = (255, 71, 87, 255),
    inner_color: tuple[int, int, int, int] = (255, 195, 18, 255),
    core_color: tuple[int, int, int, int] = (255, 245, 210, 255),
    badge_color: tuple[int, int, int, int] | None = None,
) -> Image.Image:
    ss = size * 2
    img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if bg_color is not None:
        pad = int(ss * 0.05)
        if ring_color is not None:
            d.ellipse((pad, pad, ss - pad, ss - pad), fill=bg_color, outline=ring_color, width=max(2, ss // 16))
        else:
            d.rounded_rectangle((pad, pad, ss - pad, ss - pad), radius=int(ss * 0.25), fill=bg_color)

    def pt(x: float, y: float) -> tuple[int, int]:
        return (int(ss * x), int(ss * y))

    d.polygon(
        [
            pt(0.53, 0.14),
            pt(0.73, 0.37),
            pt(0.78, 0.59),
            pt(0.69, 0.81),
            pt(0.50, 0.87),
            pt(0.31, 0.81),
            pt(0.22, 0.59),
            pt(0.28, 0.39),
            pt(0.38, 0.47),
        ],
        fill=outer_color,
    )
    d.ellipse((int(ss * 0.24), int(ss * 0.44), int(ss * 0.76), int(ss * 0.87)), fill=outer_color)

    d.polygon(
        [
            pt(0.51, 0.31),
            pt(0.65, 0.51),
            pt(0.62, 0.76),
            pt(0.50, 0.82),
            pt(0.38, 0.76),
            pt(0.35, 0.51),
        ],
        fill=inner_color,
    )
    d.ellipse((int(ss * 0.35), int(ss * 0.53), int(ss * 0.65), int(ss * 0.83)), fill=inner_color)
    d.ellipse((int(ss * 0.43), int(ss * 0.64), int(ss * 0.57), int(ss * 0.81)), fill=core_color)

    if badge_color is not None:
        d.ellipse((int(ss * 0.65), int(ss * 0.65), int(ss * 0.96), int(ss * 0.96)), fill=(17, 17, 22, 255))
        d.ellipse((int(ss * 0.70), int(ss * 0.70), int(ss * 0.91), int(ss * 0.91)), fill=badge_color)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def make_inline_flame_icon(lit_today: bool, streak_num: int | None, px: int = 16) -> ctk.CTkImage:
    outer, inner, core, _ = get_streak_tier_palette(lit_today, streak_num)
    pil_img = _draw_flame_rgba(
        size=px * 2,
        bg_color=None,
        outer_color=outer,
        inner_color=inner,
        core_color=core,
    )
    return ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(px, px))


def create_tray_flame_icon(status: str = "done") -> Image.Image:
    """Круглая иконка 32x32 / 64x64 в стиле ZapretMenu (тёмный круг с цветным кольцом и огоньком)."""
    ring_colors = {
        "done": (34, 197, 94, 255),
        "pending": (245, 158, 11, 255),
        "working": (59, 130, 246, 255),
        "error": (239, 68, 68, 255),
    }
    if status == "pending":
        outer, inner, core, _ = get_streak_tier_palette(False, None)
    else:
        outer, inner, core, _ = get_streak_tier_palette(True, 250)
    return _draw_flame_rgba(
        size=64,
        bg_color=(17, 17, 22, 255),
        ring_color=ring_colors.get(status, ring_colors["done"]),
        outer_color=outer,
        inner_color=inner,
        core_color=core,
    )


def ensure_app_ico(log_dir: Path) -> Path:
    log_dir.mkdir(exist_ok=True)
    ico_path = log_dir / "app_icon_v2.ico"
    try:
        outer, inner, core, _ = get_streak_tier_palette(True, 250)
        base = _draw_flame_rgba(
            size=256,
            bg_color=(17, 17, 22, 255),
            ring_color=(34, 197, 94, 255),
            outer_color=outer,
            inner_color=inner,
            core_color=core,
        )
        base.save(
            ico_path,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    except Exception:
        pass
    return ico_path


# --------------------------------------------------------------------------- #
# Сборка данных друзей
# --------------------------------------------------------------------------- #
def get_friend_view_models(core) -> tuple[dict, dict, list[dict]]:
    cfg = core.load_config(required=False)
    state = core.load_state()
    today = date.today().isoformat()
    last_sent = state.get("last_sent", {})
    chats_cache = state.get("chats", {})

    items: list[dict] = []
    for f in cfg.get("friends", []):
        u = core.norm_username(f.get("username", ""))
        if not u:
            continue
        c = chats_cache.get(u, {})
        is_fresh_cache = c.get("updated_date") == today

        sent_me = (last_sent.get(u) == today) or (is_fresh_cache and bool(c.get("sent_by_me_today")))
        sent_peer = is_fresh_cache and bool(c.get("sent_by_peer_today"))
        both_today = sent_me and sent_peer

        streak_num = c.get("streak_num")
        _, _, _, flame_hex = get_streak_tier_palette(both_today, streak_num)

        if both_today:
            status_text = "Горит сегодня • оба писали"
            status_color = ACCENT_GREEN_TEXT
            short_tray = "🔥 горит сегодня"
        elif sent_me:
            status_text = "Отправлено сегодня • ждём ответа"
            status_color = TEXT_MUTED
            short_tray = "⚪ отправлено (ждём друга)"
        elif sent_peer:
            status_text = "Друг писал • ждёт тебя"
            status_color = ACCENT_AMBER
            short_tray = "⏳ ждёт твоего ответа"
        else:
            status_text = "Сегодня не отправлено"
            status_color = TEXT_DIM
            short_tray = "⚪ не отправлено"

        items.append(
            {
                "username": u,
                "nickname": c.get("nickname") or u,
                "sent_me": sent_me,
                "sent_peer": sent_peer,
                "both_today": both_today,
                "streak_num": streak_num,
                "last_msg_ts": int(c.get("last_msg_ts") or 0),
                "chat_idx": int(c.get("idx") if c.get("idx") is not None else 999),
                "flame_hex": flame_hex,
                "status_text": status_text,
                "status_color": status_color,
                "short_tray": short_tray,
            }
        )

    return cfg, state, items


def build_tray_tooltip(cfg: dict, state: dict, items: list[dict], busy_text: str = "") -> str:
    if busy_text:
        return f"TikTok Streak\n{busy_text}"[:127]

    total = len(items)
    if total == 0:
        return "TikTok Streak\nСписок друзей пуст"[:127]

    done_cnt = sum(1 for i in items if i["sent_me"])
    lit_cnt = sum(1 for i in items if i["both_today"])
    return f"TikTok Streak: {done_cnt}/{total} отпр. (горят: {lit_cnt})"[:127]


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


def sort_friend_items(items: list[dict], sort_mode: str) -> list[dict]:
    if sort_mode == "Недавние":
        return sorted(
            items,
            key=lambda it: (-it["last_msg_ts"], it["chat_idx"], it["nickname"].lower()),
        )
    if sort_mode == "По серии":
        return sorted(
            items,
            key=lambda it: (-(it["streak_num"] or 0), it["nickname"].lower(), it["username"]),
        )
    if sort_mode == "По имени":
        return sorted(
            items,
            key=lambda it: (it["nickname"].lower(), it["username"]),
        )
    if sort_mode == "Не горят":
        return sorted(
            items,
            key=lambda it: (1 if it["both_today"] else 0, -(it["streak_num"] or 0), it["nickname"].lower()),
        )
    return items


# --------------------------------------------------------------------------- #
# Трей-флайаут в стиле ZapretMenu.cs
# --------------------------------------------------------------------------- #
class StreakTrayApp:
    WIDTH = 420
    HEIGHT = 590

    def __init__(self, core, start_visible: bool = False):
        set_windows_app_id()
        self.core = core
        self.start_visible = start_visible
        self.show_signal_path: Path = core.ROOT / ".show_gui"
        self.busy_text: str = ""
        self._busy_lock = threading.Lock()
        self._stopping = False
        self._modal_open = False
        self.tray_icon: pystray.Icon | None = None

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")

        self.root = ctk.CTk()
        self.root.title("TikTok Streak")
        self.root.configure(fg_color=BG_ROOT)
        self.root.overrideredirect(True)  # Без стандартной рамки Windows — чистый флайаут над треем
        self.root.attributes("-topmost", True)

        self.ico_path = ensure_app_ico(self.core.LOG_DIR)
        self._apply_window_icon()

        # Круглый логотип-бейдж в шапке (как в ZapretMenu)
        logo_pil = _draw_flame_rgba(
            size=36,
            bg_color=(24, 34, 29, 255),
            ring_color=(34, 197, 94, 255),
            outer_color=(199, 125, 255, 255),
            inner_color=(240, 170, 255, 255),
        )
        self._header_logo = ctk.CTkImage(light_image=logo_pil, dark_image=logo_pil, size=(18, 18))

        self._build_ui()
        self._position_near_tray()
        self.refresh_ui()

        # Закрытие флайаута по Esc и при клике мимо окна (если не открыто модальное окно и не идёт отправка)
        self.root.bind("<Escape>", lambda _e: self.hide_to_tray())
        self.root.bind("<FocusOut>", self._on_focus_out)

        if not start_visible:
            self.root.withdraw()
        else:
            self.root.after(50, self.show_window)

        self._start_tray_icon()

        self._daemon_thread = threading.Thread(target=self._background_daemon_loop, daemon=True)
        self._daemon_thread.start()

        self.root.after(1000, self._periodic_tick)

    def _apply_window_icon(self) -> None:
        try:
            if self.ico_path.exists():
                self.root.iconbitmap(default=str(self.ico_path))
            pil_icon = create_tray_flame_icon("done")
            self._tk_photo_icon = ImageTk.PhotoImage(pil_icon)
            self.root.wm_iconphoto(True, self._tk_photo_icon)
        except Exception:
            pass

    def _position_near_tray(self) -> None:
        _, _, wa_right, wa_bottom = get_work_area()
        x = max(12, wa_right - self.WIDTH - 12)
        y = max(12, wa_bottom - self.HEIGHT - 12)
        self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

    def _on_focus_out(self, _event=None) -> None:
        if self._modal_open or self._busy_lock.locked():
            return
        # Даём 120мс, чтобы фокус успел перейти на дочерний виджет внутри того же окна
        self.root.after(120, self._check_hide_if_unfocused)

    def _check_hide_if_unfocused(self) -> None:
        if self._modal_open or self._busy_lock.locked():
            return
        try:
            if self.root.focus_displayof() is None:
                self.hide_to_tray()
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # Системный трей
    # ------------------------------------------------------------------ #
    def _make_friend_action(self, username: str):
        def _action(icon, item):
            self.root.after(0, lambda: self.trigger_send_only(username))
        return _action

    def _build_tray_menu(self) -> pystray.Menu:
        cfg, state, items = get_friend_view_models(self.core)
        done_cnt = sum(1 for i in items if i["sent_me"])
        lit_cnt = sum(1 for i in items if i["both_today"])
        total = len(items)

        header_label = (
            f"Отправлено: {done_cnt}/{total} • Горят: {lit_cnt}/{total}"
            if total
            else "Список друзей пуст"
        )

        friend_menu_items = []
        for it in items:
            u = it["username"]
            num_str = f" {it['streak_num']}" if it.get("streak_num") else ""
            label = f"{it['nickname']} (@{u}){num_str} — {it['short_tray']}"
            friend_menu_items.append(pystray.MenuItem(label, self._make_friend_action(u)))

        if not friend_menu_items:
            friend_menu_items.append(pystray.MenuItem("Нет добавленных друзей", None, enabled=False))

        return pystray.Menu(
            pystray.MenuItem("Открыть", self._on_tray_open, default=True),
            pystray.MenuItem(header_label, None, enabled=False),
            pystray.Menu.SEPARATOR,
            *friend_menu_items,
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Отправить сейчас", self._on_tray_send_now),
            pystray.MenuItem("Обновить статусы", self._on_tray_scan),
            pystray.MenuItem("Открыть лог", self._on_tray_open_log),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", self._on_tray_quit),
        )

    def _start_tray_icon(self) -> None:
        cfg, state, items = get_friend_view_models(self.core)
        total = len(items)
        done_cnt = sum(1 for i in items if i["sent_me"])
        icon_status = "done" if (total > 0 and done_cnt == total) else "pending"

        self.tray_icon = pystray.Icon(
            "TikTokStreakKeeper",
            create_tray_flame_icon(icon_status),
            build_tray_tooltip(cfg, state, items, self.busy_text),
            menu=self._build_tray_menu(),
        )
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def update_tray(self) -> None:
        if not self.tray_icon:
            return
        try:
            cfg, state, items = get_friend_view_models(self.core)
            total = len(items)
            done_cnt = sum(1 for i in items if i["sent_me"])
            if self.busy_text:
                icon_status = "working"
            elif total > 0 and done_cnt == total:
                icon_status = "done"
            else:
                icon_status = "pending"

            self.tray_icon.icon = create_tray_flame_icon(icon_status)
            self.tray_icon.title = build_tray_tooltip(cfg, state, items, self.busy_text)
            self.tray_icon.menu = self._build_tray_menu()
        except Exception:
            pass

    def _on_tray_open(self, icon=None, item=None) -> None:
        self.root.after(0, self.toggle_flyout)

    def _on_tray_send_now(self, icon=None, item=None) -> None:
        self.root.after(0, lambda: self.trigger_send(force_all=False))

    def _on_tray_scan(self, icon=None, item=None) -> None:
        self.root.after(0, lambda: self.trigger_scan(open_import_modal=False))

    def _on_tray_open_log(self, icon=None, item=None) -> None:
        log_path = self.core.LOG_DIR / "streak.log"
        if log_path.exists() and os.name == "nt":
            os.startfile(log_path)  # type: ignore[attr-defined]

    def _on_tray_quit(self, icon=None, item=None) -> None:
        self.root.after(0, self.quit_app)

    # ------------------------------------------------------------------ #
    # Построение интерфейса 1:1 в стиле ZapretMenu.cs
    # ------------------------------------------------------------------ #
    def _build_ui(self) -> None:
        shell = ctk.CTkFrame(
            self.root,
            fg_color=BG_ROOT,
            border_color=BORDER_ROOT,
            border_width=1,
            corner_radius=14,
        )
        shell.pack(fill="both", expand=True)

        # 1. Header
        header = ctk.CTkFrame(shell, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(14, 10))

        title_left = ctk.CTkFrame(header, fg_color="transparent")
        title_left.pack(side="left")

        ctk.CTkLabel(title_left, text="", image=self._header_logo).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            title_left,
            text="TikTok Streak",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=TEXT_MAIN,
        ).pack(side="left")

        self.account_btn = ctk.CTkButton(
            title_left,
            text="Вход: Ок",
            height=22,
            width=72,
            corner_radius=6,
            fg_color=BG_BTN_SEC,
            hover_color=BG_BTN_SEC_HOVER,
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self.trigger_login,
        )
        self.account_btn.pack(side="left", padx=(8, 0))

        title_right = ctk.CTkFrame(header, fg_color="transparent")
        title_right.pack(side="right")

        self.refresh_btn = ctk.CTkButton(
            title_right,
            text="↻",
            width=28,
            height=24,
            corner_radius=6,
            fg_color=BG_ROOT,
            hover_color="#20202A",
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(family="Segoe UI", size=14),
            command=lambda: self.trigger_scan(open_import_modal=False),
        )
        self.refresh_btn.pack(side="left", padx=(0, 2))

        ctk.CTkButton(
            title_right,
            text="×",
            width=28,
            height=24,
            corner_radius=6,
            fg_color=BG_ROOT,
            hover_color="#20202A",
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(family="Segoe UI", size=16),
            command=self.hide_to_tray,
        ).pack(side="left")

        # 2. Hero Status Card
        hero = ctk.CTkFrame(
            shell,
            fg_color=BG_CARD,
            border_color=BORDER_ROOT,
            border_width=1,
            corner_radius=11,
        )
        hero.pack(fill="x", padx=16, pady=(0, 10))

        hero_inner = ctk.CTkFrame(hero, fg_color="transparent")
        hero_inner.pack(fill="x", padx=14, pady=12)

        hero_left = ctk.CTkFrame(hero_inner, fg_color="transparent")
        hero_left.pack(side="left")

        status_row = ctk.CTkFrame(hero_left, fg_color="transparent")
        status_row.pack(anchor="w")

        self._status_dot = ctk.CTkFrame(status_row, width=8, height=8, corner_radius=4, fg_color=ACCENT_AMBER)
        self._status_dot.pack(side="left", padx=(0, 7))
        self._status_dot.pack_propagate(False)

        self._status_lbl = ctk.CTkLabel(
            status_row,
            text="ПРОВЕРКА...",
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            text_color=TEXT_MUTED,
        )
        self._status_lbl.pack(side="left")

        self._hero_val_lbl = ctk.CTkLabel(
            hero_left,
            text="0 / 0  •  Горят: 0",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=TEXT_MAIN,
        )
        self._hero_val_lbl.pack(anchor="w", pady=(2, 0))

        self.send_btn = ctk.CTkButton(
            hero_inner,
            text="Отправить",
            height=30,
            width=98,
            corner_radius=8,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_HOVER,
            text_color="#090D16",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.trigger_send(force_all=False),
        )
        self.send_btn.pack(side="right")

        # 3. Primary CTA ("Найти друзей с огоньками") + Progress bar + Caption
        cta_wrap = ctk.CTkFrame(shell, fg_color="transparent")
        cta_wrap.pack(fill="x", padx=16, pady=(0, 8))

        self.scan_btn = ctk.CTkButton(
            cta_wrap,
            text="Сверить и найти друзей с огоньками",
            height=34,
            corner_radius=9,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_HOVER,
            text_color="#090D16",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: self.trigger_scan(open_import_modal=True),
        )
        self.scan_btn.pack(fill="x")

        self._progress = ctk.CTkProgressBar(
            cta_wrap,
            height=3,
            corner_radius=2,
            fg_color="#1E1E28",
            progress_color=ACCENT_GREEN,
        )
        self._progress.pack(fill="x", pady=(8, 4))
        self._progress.set(0)

        # Сортировка прямо под полоской
        sort_row = ctk.CTkFrame(cta_wrap, fg_color="transparent")
        sort_row.pack(fill="x", pady=(2, 0))

        self._caption_lbl = ctk.CTkLabel(
            sort_row,
            text="Сортировка:",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#6B7280",
        )
        self._caption_lbl.pack(side="left", padx=(0, 6))

        self.sort_seg = ctk.CTkSegmentedButton(
            sort_row,
            values=["Недавние", "По серии", "По имени", "Не горят"],
            height=22,
            corner_radius=6,
            fg_color=BG_CARD,
            selected_color="#272732",
            selected_hover_color="#323240",
            unselected_color=BG_CARD,
            unselected_hover_color=BG_CARD_HOVER,
            text_color=TEXT_ROW,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._on_sort_change,
        )
        self.sort_seg.pack(side="left", fill="x", expand=True)

        # 4. Scrollable Friends List
        self.friends_scroll = ctk.CTkScrollableFrame(
            shell,
            fg_color=BG_ROOT,
            corner_radius=0,
        )
        self.friends_scroll.pack(fill="both", expand=True, padx=12, pady=(4, 4))

        # 5. Быстрое добавление друга
        add_bar = ctk.CTkFrame(shell, fg_color="transparent")
        add_bar.pack(fill="x", padx=16, pady=(2, 4))

        self.add_user_entry = ctk.CTkEntry(
            add_bar,
            placeholder_text="+ @username друга...",
            height=26,
            corner_radius=7,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_CARD,
            text_color=TEXT_ROW,
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.add_user_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.add_user_entry.bind("<Return>", lambda _e: self._add_friend_from_entry())

        ctk.CTkButton(
            add_bar,
            text="Добавить",
            width=74,
            height=26,
            corner_radius=7,
            fg_color=BG_BTN_SEC,
            hover_color=BG_BTN_SEC_HOVER,
            text_color=TEXT_ROW,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._add_friend_from_entry,
        ).pack(side="left")

        # 6. Footer (Автозапуск, время, лог, выход)
        footer = ctk.CTkFrame(shell, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(4, 12))

        self.autostart_btn = ctk.CTkButton(
            footer,
            text="Автозапуск: —",
            width=106,
            height=22,
            corner_radius=6,
            fg_color=BG_ROOT,
            hover_color="#20202A",
            text_color=TEXT_DIM,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._toggle_autostart,
        )
        self.autostart_btn.pack(side="left")

        ctk.CTkLabel(
            footer,
            text="в",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=TEXT_DIM,
        ).pack(side="left", padx=(2, 4))

        self.time_entry = ctk.CTkEntry(
            footer,
            width=48,
            height=22,
            corner_radius=6,
            fg_color=BG_CARD,
            border_width=1,
            border_color=BORDER_CARD,
            text_color=TEXT_ROW,
            justify="center",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
        )
        self.time_entry.pack(side="left")
        self.time_entry.bind("<Return>", lambda _e: self._save_send_time())
        self.time_entry.bind("<FocusOut>", lambda _e: self._save_send_time())

        ctk.CTkButton(
            footer,
            text="Выход",
            width=52,
            height=22,
            corner_radius=6,
            fg_color=BG_ROOT,
            hover_color="#20202A",
            text_color=TEXT_DIM,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self.quit_app,
        ).pack(side="right")

        ctk.CTkButton(
            footer,
            text="Лог",
            width=40,
            height=22,
            corner_radius=6,
            fg_color=BG_ROOT,
            hover_color="#20202A",
            text_color=TEXT_DIM,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._on_tray_open_log,
        ).pack(side="right", padx=(0, 2))

    # ------------------------------------------------------------------ #
    # Обновление UI
    # ------------------------------------------------------------------ #
    def refresh_ui(self) -> None:
        cfg, state, items = get_friend_view_models(self.core)
        total = len(items)
        done_cnt = sum(1 for i in items if i["sent_me"])
        lit_cnt = sum(1 for i in items if i["both_today"])

        if self.busy_text:
            self._status_dot.configure(fg_color=ACCENT_AMBER)
            self._status_lbl.configure(text=self.busy_text.upper(), text_color=ACCENT_AMBER)
            self.send_btn.configure(state="disabled")
            self.scan_btn.configure(state="disabled")
            self.refresh_btn.configure(state="disabled")
            self._progress.set(0.5)
        else:
            self.send_btn.configure(state="normal")
            self.scan_btn.configure(state="normal")
            self.refresh_btn.configure(state="normal")
            self._progress.set(done_cnt / total if total > 0 else 0)

            if total > 0 and done_cnt == total:
                self._status_dot.configure(fg_color=ACCENT_GREEN)
                self._status_lbl.configure(text="ОТПРАВЛЕНО", text_color=ACCENT_GREEN)
                self.send_btn.configure(
                    text="Дослать",
                    fg_color="#272732",
                    hover_color="#323240",
                    text_color=TEXT_ROW,
                )
            else:
                self._status_dot.configure(fg_color=ACCENT_AMBER)
                self._status_lbl.configure(text="ОЖИДАНИЕ", text_color=ACCENT_AMBER)
                self.send_btn.configure(
                    text="Отправить",
                    fg_color=ACCENT_GREEN,
                    hover_color=ACCENT_GREEN_HOVER,
                    text_color="#090D16",
                )

        self._hero_val_lbl.configure(text=f"{done_cnt} / {total}  •  Горят: {lit_cnt}")

        if self.root.focus_get() != getattr(self.time_entry, "_entry", None):
            self.time_entry.delete(0, "end")
            self.time_entry.insert(0, cfg.get("send_time", "12:00"))

        auto_on = is_autostart_enabled()
        self.autostart_btn.configure(
            text="Автозапуск: Вкл" if auto_on else "Автозапуск: Выкл",
            text_color=ACCENT_GREEN if auto_on else TEXT_DIM,
        )

        if is_profile_logged_in(self.core):
            self.account_btn.configure(text="Вход: Ок", text_color=ACCENT_GREEN_TEXT)
        else:
            self.account_btn.configure(text="Войти", text_color=ACCENT_RED)

        sort_mode = cfg.get("sort_by", "Недавние")
        if sort_mode not in ("Недавние", "По серии", "По имени", "Не горят"):
            sort_mode = "Недавние"
        self.sort_seg.set(sort_mode)
        sorted_items = sort_friend_items(items, sort_mode)

        for child in self.friends_scroll.winfo_children():
            child.destroy()

        if not sorted_items:
            ctk.CTkLabel(
                self.friends_scroll,
                text="Список пуст — нажми кнопку выше,\nчтобы найти друзей с огоньками.",
                font=ctk.CTkFont(family="Segoe UI", size=12),
                text_color=TEXT_DIM,
                justify="center",
            ).pack(pady=40)
        else:
            for it in sorted_items:
                self._render_friend_row(it)

        self.update_tray()

    def _render_friend_row(self, it: dict) -> None:
        is_lit = it["both_today"]
        row = ctk.CTkFrame(
            self.friends_scroll,
            fg_color=BG_BEST if is_lit else BG_CARD,
            border_color=BORDER_BEST if is_lit else BORDER_CARD,
            border_width=1,
            corner_radius=8,
        )
        row.pack(fill="x", padx=2, pady=(0, 5))

        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", fill="x", expand=True, padx=11, pady=8)

        top_line = ctk.CTkFrame(info, fg_color="transparent")
        top_line.pack(anchor="w")

        ctk.CTkLabel(
            top_line,
            text=it["nickname"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=ACCENT_GREEN_TEXT if is_lit else TEXT_ROW,
        ).pack(side="left")

        flame_img = make_inline_flame_icon(is_lit, it["streak_num"], px=15)
        flame_lbl = ctk.CTkLabel(top_line, text="", image=flame_img, cursor="hand2")
        flame_lbl.pack(side="left", padx=(6, 2))

        num_text = str(it["streak_num"]) if it["streak_num"] else "—"
        num_lbl = ctk.CTkLabel(
            top_line,
            text=num_text,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=it["flame_hex"],
            cursor="hand2",
        )
        num_lbl.pack(side="left")

        u = it["username"]
        cur_num = it["streak_num"]
        flame_lbl.bind("<Button-1>", lambda _e, user=u, n=cur_num: self._prompt_streak_num(user, n))
        num_lbl.bind("<Button-1>", lambda _e, user=u, n=cur_num: self._prompt_streak_num(user, n))

        ctk.CTkLabel(
            info,
            text=f"@{u}  •  {it['status_text']}",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=it["status_color"],
        ).pack(anchor="w")

        ctk.CTkButton(
            row,
            text="×",
            width=24,
            height=24,
            corner_radius=6,
            fg_color="transparent",
            hover_color="#2A1C22",
            text_color=TEXT_DIM,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=lambda username=u: self._remove_friend(username),
        ).pack(side="right", padx=(2, 8))

        ctk.CTkButton(
            row,
            text="Шли",
            width=44,
            height=24,
            corner_radius=6,
            fg_color=BG_BTN_SEC,
            hover_color=BG_BTN_SEC_HOVER,
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=lambda username=u: self.trigger_send_only(username),
        ).pack(side="right", padx=2)

    def _prompt_streak_num(self, username: str, current_num: int | None) -> None:
        self._modal_open = True
        try:
            dlg = ctk.CTkInputDialog(
                text=f"Укажи текущее количество дней огонька с @{username}:",
                title="Дни серии",
            )
            val = dlg.get_input()
        finally:
            self._modal_open = False
        if val is None:
            return
        val = val.strip()
        if not val.isdigit():
            return
        st = self.core.load_state()
        entry = st.setdefault("chats", {}).setdefault(username, {"username": username})
        entry["streak_num"] = int(val)
        entry["streak_num_date"] = date.today().isoformat()
        self.core.save_state(st)
        self.refresh_ui()

    # ------------------------------------------------------------------ #
    # Настройки и управление списком
    # ------------------------------------------------------------------ #
    def _on_sort_change(self, value: str) -> None:
        cfg = self.core.load_config(required=False)
        cfg.pop("selectors", None)
        cfg["sort_by"] = value
        with self.core.CONFIG_PATH.open("w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        self.refresh_ui()

    def _save_send_time(self) -> None:
        raw = self.time_entry.get().strip()
        try:
            val = datetime.strptime(raw, "%H:%M").strftime("%H:%M")
        except ValueError:
            return
        cfg = self.core.load_config(required=False)
        cfg.pop("selectors", None)
        if cfg.get("send_time") != val:
            cfg["send_time"] = val
            with self.core.CONFIG_PATH.open("w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            self.update_tray()

    def _toggle_autostart(self) -> None:
        if os.name != "nt":
            return
        if not is_autostart_enabled():
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}" daemon'
            else:
                pyw = self.core.ROOT / ".venv" / "Scripts" / "pythonw.exe"
                script = self.core.ROOT / "streak.py"
                cmd = f'"{pyw}" "{script}" daemon'
            subprocess.run(
                ["reg", "add", RUN_REG_KEY, "/v", TASK_NAME, "/t", "REG_SZ", "/d", cmd, "/f"],
                capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            subprocess.run(
                ["reg", "delete", RUN_REG_KEY, "/v", TASK_NAME, "/f"],
                capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        self.refresh_ui()

    def _add_friend_from_entry(self) -> None:
        raw = self.add_user_entry.get().strip()
        if not raw:
            return
        cfg = self.core.load_config(required=False)
        cfg.pop("selectors", None)
        existing = {self.core.norm_username(f.get("username", "")) for f in cfg.get("friends", [])}
        added = False
        for part in raw.replace(",", " ").split():
            u = self.core.norm_username(part)
            if u and u not in existing:
                cfg.setdefault("friends", []).append({"username": u})
                existing.add(u)
                added = True
        if added:
            with self.core.CONFIG_PATH.open("w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        self.add_user_entry.delete(0, "end")
        self.refresh_ui()

    def _remove_friend(self, username: str) -> None:
        cfg = self.core.load_config(required=False)
        cfg.pop("selectors", None)
        cfg["friends"] = [
            f for f in cfg.get("friends", []) if self.core.norm_username(f.get("username", "")) != username
        ]
        with self.core.CONFIG_PATH.open("w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        self.refresh_ui()

    # ------------------------------------------------------------------ #
    # Фоновые задачи
    # ------------------------------------------------------------------ #
    def _run_in_bg(self, label: str, fn) -> None:
        if not self._busy_lock.acquire(blocking=False):
            return
        self.busy_text = label
        self.root.after(0, self.refresh_ui)

        def worker():
            try:
                fn()
            except Exception as e:
                self.core.log.error("Ошибка (%s): %s", label, e)
            finally:
                self.busy_text = ""
                self._busy_lock.release()
                self.root.after(0, self.refresh_ui)

        threading.Thread(target=worker, daemon=True).start()

    def trigger_send(self, force_all: bool = False) -> None:
        self._run_in_bg(
            "Отправка...",
            lambda: self.core.cmd_run(
                Namespace(force=True, dry_run=False, only=None, respect_chat_history=not force_all)
            ),
        )

    def trigger_send_only(self, username: str) -> None:
        self._run_in_bg(
            f"Отправка @{username}...",
            lambda: self.core.cmd_run(
                Namespace(force=True, dry_run=False, only=[username], respect_chat_history=False)
            ),
        )

    def trigger_login(self) -> None:
        self._modal_open = True

        def do_login():
            try:
                self.core.cmd_login(Namespace())
            finally:
                self._modal_open = False

        self._run_in_bg("Вход в TikTok...", do_login)

    def trigger_scan(self, open_import_modal: bool = True) -> None:
        def do_scan():
            chats = self.core.scan_streaks()
            if open_import_modal and chats:
                self.root.after(0, lambda: self._show_scan_results_modal(chats))

        self._run_in_bg("Сверка чатов...", do_scan)

    def _show_scan_results_modal(self, chats: list[dict]) -> None:
        cfg = self.core.load_config(required=False)
        existing = {self.core.norm_username(f.get("username", "")) for f in cfg.get("friends", [])}
        valid = [c for c in chats if c.get("username")]
        if not valid:
            return

        self._modal_open = True
        win = ctk.CTkToplevel(self.root)
        win.title("Чаты TikTok")
        win.geometry("460x440")
        win.configure(fg_color=BG_ROOT)
        win.attributes("-topmost", True)

        def on_close():
            self._modal_open = False
            win.destroy()
            self.show_window()

        win.protocol("WM_DELETE_WINDOW", on_close)

        ctk.CTkLabel(
            win,
            text="Выбери друзей для добавления:",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=TEXT_MAIN,
        ).pack(anchor="w", padx=16, pady=(14, 6))

        scroll = ctk.CTkScrollableFrame(win, fg_color=BG_CARD, corner_radius=10)
        scroll.pack(fill="both", expand=True, padx=16, pady=6)

        checks: list[tuple[str, ctk.CTkCheckBox]] = []
        for c in valid:
            u = c["username"]
            already = u in existing
            is_streak = bool(c.get("has_streak_interaction")) or bool(c.get("streak_num")) or c.get("days_since_last_msg", 99) <= 3
            num_txt = f" • {c['streak_num']} дн." if c.get("streak_num") else ""

            row = ctk.CTkFrame(scroll, fg_color="#1F1F28", corner_radius=8)
            row.pack(fill="x", padx=4, pady=3)

            cb = ctk.CTkCheckBox(
                row,
                text=f"{c.get('nickname', u)} (@{u}){num_txt}",
                font=ctk.CTkFont(family="Segoe UI", size=12),
                text_color=ACCENT_GREEN_TEXT if already else TEXT_MAIN,
            )
            cb.pack(anchor="w", padx=10, pady=7)
            if already or is_streak:
                cb.select()
            if already:
                cb.configure(state="disabled")
            else:
                checks.append((u, cb))

        def apply_selected():
            cfg_now = self.core.load_config(required=False)
            cfg_now.pop("selectors", None)
            cur_set = {self.core.norm_username(f.get("username", "")) for f in cfg_now.get("friends", [])}
            for u, cb in checks:
                if cb.get() == 1 and u not in cur_set:
                    cfg_now.setdefault("friends", []).append({"username": u})
                    cur_set.add(u)
            with self.core.CONFIG_PATH.open("w", encoding="utf-8") as f:
                json.dump(cfg_now, f, ensure_ascii=False, indent=2)
            on_close()
            self.refresh_ui()

        btn_bar = ctk.CTkFrame(win, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=12)

        ctk.CTkButton(
            btn_bar,
            text="Добавить",
            width=96,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_HOVER,
            text_color="#090D16",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=apply_selected,
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btn_bar,
            text="Закрыть",
            width=80,
            fg_color=BG_BTN_SEC,
            hover_color=BG_BTN_SEC_HOVER,
            command=on_close,
        ).pack(side="right")

    # ------------------------------------------------------------------ #
    # Фоновый цикл демона и управление флайаутом
    # ------------------------------------------------------------------ #
    def _background_daemon_loop(self) -> None:
        while not self._stopping:
            rc = 0
            if not self._busy_lock.locked():
                try:
                    with self._busy_lock:
                        self.busy_text = "Фоновая проверка..."
                        self.root.after(0, self.update_tray)
                        rc = self.core.cmd_run(
                            Namespace(force=False, dry_run=False, only=None, respect_chat_history=True)
                        )
                except SystemExit:
                    pass
                except Exception:
                    self.core.log.exception("Ошибка в цикле демона")
                finally:
                    self.busy_text = ""
                    self.root.after(0, self.refresh_ui)
            wait_sec = 1800 if rc == 2 else 300
            for _ in range(wait_sec):
                if self._stopping:
                    return
                time.sleep(1)

    def _periodic_tick(self) -> None:
        if self._stopping:
            return
        if self.show_signal_path.exists():
            try:
                self.show_signal_path.unlink(missing_ok=True)
            except Exception:
                pass
            self.show_window()
        self.root.after(1500, self._periodic_tick)

    def toggle_flyout(self) -> None:
        if self.root.state() == "normal" and self.root.winfo_viewable():
            self.hide_to_tray()
        else:
            self.show_window()

    def show_window(self) -> None:
        self._position_near_tray()
        self.refresh_ui()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide_to_tray(self) -> None:
        self.root.withdraw()
        self.update_tray()

    def quit_app(self) -> None:
        self._stopping = True
        try:
            if self.tray_icon:
                self.tray_icon.stop()
        except Exception:
            pass
        try:
            self.core.DAEMON_PID_PATH.unlink(missing_ok=True)
        except Exception:
            pass
        self.root.quit()
        self.root.destroy()

    def run(self) -> int:
        self.root.mainloop()
        return 0


def run_daemon_with_tray(core, open_window: bool = False) -> int:
    set_windows_app_id()
    core.DAEMON_PID_PATH.write_text(str(os.getpid()), encoding="utf-8")
    core.log.info("Фоновый сервис TikTok Streak Keeper с иконкой в трее запущен (PID %d)", os.getpid())
    try:
        app = StreakTrayApp(core, start_visible=open_window)
        return app.run()
    finally:
        core.DAEMON_PID_PATH.unlink(missing_ok=True)


def launch_gui_or_signal_tray(core) -> int:
    set_windows_app_id()
    pid_file = core.DAEMON_PID_PATH
    if pid_file.exists():
        try:
            old_pid = int(pid_file.read_text(encoding="utf-8").strip())
            if old_pid != os.getpid() and core.is_pid_alive(old_pid):
                (core.ROOT / ".show_gui").write_text("1", encoding="utf-8")
                return 0
        except Exception:
            pass

    return run_daemon_with_tray(core, open_window=True)
