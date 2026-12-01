# 🔥 TikTok Streak Keeper (v3.0)

Минималистичный тёмный трей-флайаут для автоматического поддержания огоньков (streaks) с друзьями в TikTok на Windows. Открывается в правом нижнем углу над системным треем, не висит в панели задач и раз в сутки сам проверяет друзей и отправляет `🔥`, если сегодня ты им ещё не писал.

> **TikTok Auto Streak Bot for Windows** — keep your TikTok streaks alive automatically in the background with a clean dark tray flyout, system tray icon, and standalone `.exe` (no Python required).

<p align="center">
  <img src="assets/preview-v3.png" alt="TikTok Streak Keeper GUI" width="420" />
</p>

## Возможности / Features

- **Трей-флайаут без рамки Windows (в стиле [zapret-menu](https://github.com/frizonov/zapret-menu)):**
  - открывается над системным треем по клику на круглую иконку с огоньком;
  - не занимает место в панели задач и сворачивается сам при клике мимо окна или по `Esc`.
- **Готовый `.exe` без установки Python** — скачай один файл и запускай двойным кликом (работает через встроенный в Windows Microsoft Edge).
- **Цветные огоньки по длине серии (как в TikTok)** — серый огонёк, если сегодня ещё не горит с обеих сторон, и цветной по уровню серии (`200+` фиолетовый, `100–199` розовый, `30–99` красный, `<30` оранжевый), когда оба написали.
- **Сортировка чатов** — `Недавние` (по времени последнего сообщения), `По серии`, `По имени`, `Не горят`.
- **Сам находит огоньки** — сканирует чаты на `tiktok.com/messages`, определяет друзей с активными сериями и добавляет их в список.
- **Защита от дублей** — проверяет и локальную базу (`state.json`), и реальную историю чата в TikTok (если ты уже написал человеку с телефона, второй раз не отправит).
- **Умная пауза на капче** — если TikTok попросит пройти проверку или заново войти в аккаунт, скрипт выведет окно браузера на экран, подождёт решения и продолжит работу.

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
