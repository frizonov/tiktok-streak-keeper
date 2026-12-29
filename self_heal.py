#!/usr/bin/env python3
"""
AI self-healing module for TikTok Streak Keeper.
Uses any OpenAI-compatible aggregator API to repair broken CSS/Playwright selectors
WITHOUT modifying Python source code or leaking chat message text.
"""
from __future__ import annotations

import json
import logging
import urllib.request
from pathlib import Path
from typing import Any

log = logging.getLogger("streak")

# Extract compact structural DOM without private text/messages.
_SNAPSHOT_JS = r"""
() => {
  const ATTRS = ['data-e2e', 'role', 'contenteditable', 'aria-label', 'type', 'name', 'id', 'placeholder', 'data-testid'];
  const out = [];
  const MAX_NODES = 260;

  function pushNode(el, depth) {
    if (out.length >= MAX_NODES || !el || el.nodeType !== 1) return;
    const tag = el.tagName.toLowerCase();
    if (tag === 'script' || tag === 'style' || tag === 'svg' || tag === 'path' || tag === 'noscript') return;

    const parts = [];
    let interesting = (tag === 'input' || tag === 'textarea' || tag === 'button' || el.getAttribute('contenteditable') === 'true');
    for (const a of ATTRS) {
      const v = el.getAttribute(a);
      if (v) {
        interesting = true;
        const clean = v.length > 60 ? v.slice(0, 60) : v;
        parts.push(`${a}="${clean}"`);
      }
    }
    const cls = (typeof el.className === 'string' && el.className.trim())
      ? el.className.trim().split(/\s+/).slice(0, 3).join(' ')
      : '';
    if (interesting) {
      if (cls) parts.push(`class="${cls.slice(0, 60)}"`);
      out.push(`${'  '.repeat(Math.min(depth, 6))}<${tag} ${parts.join(' ')}>`);
    }
    for (const ch of el.children) {
      pushNode(ch, interesting ? depth + 1 : depth);
      if (out.length >= MAX_NODES) break;
    }
  }

  const root = document.querySelector('main, [role="main"], #app') || document.body;
  pushNode(root, 0);
  return out.join('\n');
}
"""

_KEY_HINTS = {
    "message_input": "Поле ввода сообщения в открытом чате TikTok DM (обычно contenteditable div / DraftEditor / textbox).",
    "chat_list_items": "Элемент (карточка) одного диалога в левом списке чатов TikTok DM.",
    "chat_header_username": "Username (@uniqueid) собеседника в шапке открытого чата TikTok DM.",
    "chat_header_nickname": "Отображаемое имя (nickname) собеседника в шапке открытого чата TikTok DM.",
    "message_button": "Кнопка открытия переписки / Message на странице профиля TikTok.",
}


def list_models(base_url: str, api_key: str, timeout: int = 15) -> list[str]:
    """Fetch available model IDs from an OpenAI-compatible aggregator."""
    url = base_url.rstrip("/") + "/models"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    items = data.get("data") or []
    return sorted(str(it.get("id")) for it in items if isinstance(it, dict) and it.get("id"))


def get_dom_snapshot(page: Any) -> str:
    try:
        return str(page.evaluate(_SNAPSHOT_JS) or "")
    except Exception as e:
        log.debug("Не удалось снять DOM-снимок для автофикса: %s", e)
        return ""


def _ask_llm_for_selector(
    cfg: dict[str, Any],
    key: str,
    old_selectors: list[str],
    snapshot: str,
) -> dict[str, str] | None:
    ai_cfg = cfg.get("ai_autofix")
    if not isinstance(ai_cfg, dict):
        return None
    base_url = str(ai_cfg.get("base_url") or "").strip()
    api_key = str(ai_cfg.get("api_key") or "").strip()
    model = str(ai_cfg.get("model") or "").strip()
    if not (base_url and api_key and model):
        return None

    hint = _KEY_HINTS.get(key, f"DOM element for key '{key}'")
    prompt = (
        "Ты помогаешь починить CSS/Playwright-селектор для веб-версии TikTok Messages.\n"
        f"Нужный элемент: {key} — {hint}\n"
        f"Старые неработающие селекторы: {json.dumps(old_selectors, ensure_ascii=False)}\n\n"
        "Ниже структурный DOM страницы (без текстов переписок):\n"
        f"```html\n{snapshot[:12000]}\n```\n\n"
        "Верни СТРОГО JSON без markdown-обёртки:\n"
        '{"selector": "новый надёжный CSS-селектор (предпочтительно по data-e2e/role/contenteditable)", "reason": "коротко что изменилось"}'
    )

    body = json.dumps(
        {
            "model": model,
            "temperature": 0.1,
            "max_tokens": 220,
            "messages": [
                {"role": "system", "content": "Отвечай только валидным JSON."},
                {"role": "user", "content": prompt},
            ],
        }
    ).encode("utf-8")

    url = base_url.rstrip("/") + "/chat/completions"
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    content = (((raw.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`").lstrip("json").strip()
    parsed = json.loads(content)
    sel = str(parsed.get("selector") or "").strip()
    if not sel or len(sel) > 200:
        return None
    return {"selector": sel, "reason": str(parsed.get("reason") or "").strip()}


def try_heal_selector(
    page: Any,
    cfg: dict[str, Any],
    config_path: Path,
    selectors: dict[str, list[str]],
    key: str,
    notify_fn=None,
) -> Any | None:
    """
    Attempt to heal a broken selector via the configured LLM aggregator.
    Verifies the candidate live on `page` before persisting to `config.json`.
    Returns the matching Playwright Locator if fixed, otherwise None.
    """
    ai_cfg = cfg.get("ai_autofix")
    if not isinstance(ai_cfg, dict) or not ai_cfg.get("enabled", True):
        return None
    if not (ai_cfg.get("base_url") and ai_cfg.get("api_key") and ai_cfg.get("model")):
        return None

    snapshot = get_dom_snapshot(page)
    if not snapshot:
        return None

    old_list = list(selectors.get(key) or [])
    try:
        suggestion = _ask_llm_for_selector(cfg, key, old_list, snapshot)
    except Exception as e:
        log.warning("AI autofix error for '%s': %s", key, e)
        return None

    if not suggestion:
        return None

    new_sel = suggestion["selector"]
    try:
        loc = page.locator(new_sel)
        cnt = loc.count()
        if cnt <= 0:
            log.info("AI autofix suggested '%s' for '%s', но count == 0", new_sel, key)
            return None
        target = loc.first
        if not target.is_visible(timeout=2000):
            return None
    except Exception as e:
        log.info("AI autofix selector '%s' invalid: %s", new_sel, e)
        return None

    # Persist verified selector to the front of config["selectors"][key]
    new_list = [new_sel] + [s for s in old_list if s != new_sel]
    selectors[key] = new_list
    try:
        disk_cfg = json.loads(config_path.read_text(encoding="utf-8"))
        disk_sel = disk_cfg.setdefault("selectors", {})
        disk_sel[key] = new_list
        config_path.write_text(json.dumps(disk_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        log.warning("Не удалось сохранить починенный селектор в config.json: %s", e)

    log.info("🔧 AI autofix починил '%s': %s (%s)", key, new_sel, suggestion["reason"])
    if callable(notify_fn):
        notify_fn(
            "TikTok Streak Keeper",
            f"🔧 Починил селектор «{key}» через AI ({ai_cfg.get('model')}): {new_sel}",
        )
    return target
