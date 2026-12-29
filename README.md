# 🔥 TikTok Streak Keeper (v4.0)

<p align="center">
  <a href="https://github.com/frizonov/tiktok-streak-keeper/releases/latest"><img src="https://img.shields.io/github/v/release/frizonov/tiktok-streak-keeper?style=flat-square&color=d9385a" alt="Release" /></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0078D6?style=flat-square" alt="Platform" />
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/github/license/frizonov/tiktok-streak-keeper?style=flat-square" alt="License" />
</p>

Минималистичный трей-флайаут для автоматического поддержания огоньков (streaks) с друзьями в TikTok на Windows. Новый интерфейс **Material You (тёмная и светлая темы)** работает поверх встроенного в Windows **Edge WebView2** с мгновенным переключением `☀ / ☾`, цветными эмодзи и ровными SVG-иконками.

> **TikTok Auto Streak Bot for Windows** — keep your TikTok streaks alive automatically in the background with a sleek Material You WebView2 flyout (dark & light themes), per-friend custom messages, system tray icon, and standalone `.exe`.

<p align="center">
  <img src="assets/preview-v4-dark.png" alt="TikTok Streak Keeper v4 Dark Theme" width="380" />
  &nbsp;&nbsp;
  <img src="assets/preview-v4-light.png" alt="TikTok Streak Keeper v4 Light Theme" width="380" />
</p>

## Возможности / Features

- **Новый интерфейс v4.0 на Edge WebView2 (`pywebview`) + `DESIGN.md`:**
  - две темы **Material You Coral** — тёмная и светлая — мгновенное переключение кнопкой `☀ / ☾` в шапке (выбор сохраняется в `config.json`);
  - плавные анимации, цветные эмодзи, векторные SVG-иконки и нативные скруглённые углы Windows 11.
- **Персональные сообщения для каждого друга (`✎`):** задавай свой текст каждому контакту (или несколько вариантов через `|`, бот выберет случайный). Текущее сообщение отображается прямо в карточке друга.
- **Ручная правка дней серии:** кликни по бейджу с огоньком слева, чтобы быстро поправить число дней.
- **Сортировка чатов** — `Недавние`, `По серии`, `По имени`, `Не горят`.
- **Сам находит огоньки** — сканирует чаты на `tiktok.com/messages`, определяет друзей с активными сериями и добавляет их в список.
- **Защита от дублей** — проверяет и локальную базу (`state.json`), и реальную историю чата в TikTok (если ты уже написал человеку с телефона, второй раз не отправит).
- **Опциональные уведомления в Telegram** — при желании можно указать `telegram_bot_token` в `config.json` (локально, в Git не попадает), чтобы получать отчёты и ошибки на телефон.
- **Автопроверка обновлений** — в нижней панели всегда отображается текущая версия (`v4.1.0 · ок`) или кнопка **`Обновить до vX.Y.Z`**, если вышел новый релиз на GitHub.
- **Автолечение вёрстки (AI Autofix, опционально)** — если TikTok поменяет селекторы, программа может сама починить их через любой OpenAI-совместимый API без перекачивания нового `.exe` (подробнее ниже).
- **Умная пауза на капче** — если TikTok попросит пройти проверку или заново войти в аккаунт, скрипт выведет окно браузера на экран, подождёт решения и продолжит работу.

## Автолечение вёрстки (AI Autofix)

Если не хочешь каждый раз ждать фикс и заново скачивать новый `.exe`, когда TikTok меняет вёрстку, можно включить **опциональное автолечение селекторов (`self_heal.py`)**.

Добавь в свой локальный `config.json` блок `ai_autofix` (файл находится в `.gitignore` — ключи никуда не загружаются):

```json
"ai_autofix": {
  "enabled": true,
  "base_url": "https://api.deepseek.com/v1",
  "api_key": "ТВОЙ_API_КЛЮЧ",
  "model": "deepseek-chat"
}
```

- Работает с **любым OpenAI-совместимым API / агрегатором** (DeepSeek, OpenRouter, fastllm и др.).
- В API отправляется **только структура тегов и атрибутов** (`data-e2e`, `role`, `contenteditable`, `aria-label`) — **без текстов личных сообщений**.
- Новый селектор сначала проверяется вживую на открытой странице (`count > 0` и видимость), и только потом сохраняется в `config.json["selectors"]` с уведомлением в Telegram.

## Потребление ресурсов / Resource Usage

| Режим | ОЗУ (RAM) | CPU | Комментарий |
| --- | :---: | :---: | --- |
| В трее (ожидание, 23ч 59м) | `~15–30 МБ` | `0%` | Браузер полностью закрыт |
| Открытое окно (Edge WebView2) | `~80–150 МБ` | `< 1%` | Использует встроенный WebView2 Windows |
| Отправка раз в сутки (~30–40 сек) | `~300–500 МБ` | кратковременно | Edge запускается на момент отправки и сразу закрывается |

## Приватность и безопасность

- Авторизация проходит напрямую в окне `tiktok.com` — программа **не запрашивает и не хранит ваш пароль**.
- Сессия браузера, список друзей, конфиг и логи (`profile/`, `config.json`, `state.json`, `logs/`) хранятся **только локально** на вашем ПК и не отправляются никуда (кроме самого TikTok и вашего личного Telegram-бота, если вы сами указали токен).

---

## Быстрая установка / Quick Start

### Способ 1: Скачать готовый `.exe` (рекомендуется)
1. Скачай **`TikTokStreakKeeper.exe`** со страницы **[Releases](https://github.com/frizonov/tiktok-streak-keeper/releases/latest)**.
2. Положи его в отдельную папку (например, на Рабочем столе) и запусти двойным кликом.

*(Либо скачай и запусти одной командой в PowerShell):*
```powershell
$dir = "$HOME\Desktop\TikTokStreakKeeper"; New-Item -ItemType Directory -Path $dir -Force | Out-Null; Invoke-WebRequest "https://github.com/frizonov/tiktok-streak-keeper/releases/latest/download/TikTokStreakKeeper.exe" -OutFile "$dir\TikTokStreakKeeper.exe"; Start-Process "$dir\TikTokStreakKeeper.exe"
```

<details>
<summary>Способ 2: Запуск из исходников (Python / Git)</summary>

1. Установи Python 3.10+:
   ```powershell
   winget install -e --id Python.Python.3.12 --scope machine
   ```
2. Скачай и запусти:
   ```powershell
   git clone https://github.com/frizonov/tiktok-streak-keeper.git
   cd tiktok-streak-keeper
   .\start.bat
   ```
3. Собрать собственный `.exe`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
   ```
</details>

---

## Первая настройка

1. Запусти **`TikTokStreakKeeper.exe`** — в правом нижнем углу над треем откроется окно **TikTok Streak**.
2. Нажми **`Войти`** в шапке — откроется браузер. Войди в свой аккаунт TikTok и закрой окно браузера (кнопка сменится на **`Вход: Ок`**).
3. Нажми зелёную кнопку **`Сверить и найти друзей с огоньками`** — программа просканирует чаты и предложит отметить друзей (или добавь ники вручную через `+ @username`).
4. Нажми **`Отправить`** (и включи **`Автозапуск`** внизу слева, задав удобное время, например `12:00`).
5. Кликни мимо окна — флайаут свернётся в системный трей и будет работать в фоне.

---

> [!WARNING]
> Проект создан в ознакомительных целях, никак не связан с **TikTok / ByteDance** и не является официальным приложением. Автоматизация действий может нарушать правила платформы — вы используете программу исключительно **на свой страх и риск**. Скрипт не обходит капчи и проверки безопасности: при их появлении он открывает окно браузера и ждёт ручного прохождения.

---

## Лицензия

[MIT](LICENSE) — можно свободно использовать, изменять и распространять код на свой страх и риск (подробнее см. файл `LICENSE`).
