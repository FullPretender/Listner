# Архитектура Listner

Документ для людей и нейроагентов: как устроено приложение, где что лежит и куда вносить правки.
Если вы меняете архитектуру (модули, потоки, состояния, конфиг, упаковку), обновите этот файл в том же изменении.

## 1. Суть и ограничения

Listner: небольшое приложение для Linux, которое слушает микрофон, расшифровывает русскую речь локально через
`faster-whisper` и выдаёт текст в поле окна, в буфер обмена или прямо в активное приложение.

- Только **X11** (глобальные клавиши через `pynput`, вставка и фокус через `xdotool`, буфер через `xclip`). Wayland не поддерживается.
- Только **CPU** (на машине нет NVIDIA): модель `small`, `compute_type="int8"`, `cpu_threads=4`, `beam_size=5` (выбрано по замерам, см. `spike/NOTES.md`).
- Язык по умолчанию **русский** (`Config.language`), UI только на русском.
- Приложение для одного пользователя и одной машины. Системные зависимости (`xdotool`, `xclip`, `xprop`, `libportaudio2`, `libxcb-cursor0`) берутся из системы, в AppImage не упакованы.
- Стек: Python 3.12, **PySide6-Essentials** (окно, трей, потоки, сокеты), `sounddevice` + `numpy` (запись), `faster-whisper` (STT), `pynput` (хоткей).

## 2. Поток данных

```mermaid
flowchart LR
  button[ButtonInWindow] --> engine
  hotkey[GlobalHotkey_pynput] --> bridge[HotkeyBridge_Qt_signals] --> engine
  tray[TrayMenu] --> engine
  engine[Engine] -->|start| recorder[Recorder_16k_mono]
  recorder -->|"stop returns numpy audio"| work[Engine._work_thread]
  work --> check[check_audio]
  check --> stt[Transcriber_faster_whisper]
  stt -->|textReady| window[MainWindow_text_field]
  stt --> paste[paste.paste_text]
  paste --> target[Active_X11_window]
```

Сценарий «хоткей»: нажатие -> `HotkeyMatcher` -> сигнал `HotkeyBridge` (из потока pynput в GUI-поток) -> `Engine.toggle("hotkey")`
-> `Engine.start_recording` запоминает активное окно (`xdotool getactivewindow`), играет звук, открывает `Recorder`
-> повторное нажатие -> `Engine.stop_recording` останавливает запись и запускает поток `transcribe`
-> `check_audio` (длина, пик) -> `Transcriber.transcribe` (нормализация громкости, VAD, фильтр галлюцинаций)
-> `textReady` (текст в поле окна) -> опционально `xclip` + возврат фокуса + `Ctrl+V` / `Ctrl+Shift+V`.

Если запись запущена кнопкой в окне Listner (`source="ui"`), целевое окно не запоминается, и текст остаётся в поле.
Если хоткей нажат, когда активно само окно Listner, вставка тоже пропускается (`Engine._own_windows`).

## 3. Карта модулей

Пакет `listner/` (точка входа `main.py` для запуска из исходников, `python -m listner`, и для AppImage):

- `__init__.py`: `__version__` (единственный источник версии), `build_info()`, `version_string()`.
- `cli.py`: разбор аргументов (`--hidden`, `--version`), логирование (`~/.config/listner/listner.log`), `QApplication`, single-instance, запуск `ListnerApp`.
- `config.py`: dataclass `Config` + загрузка/сохранение `~/.config/listner/config.json`, `validate()`, список классов терминалов.
- `state.py`: `State` и потокобезопасный `StateMachine` (чистая логика, без Qt и аудио).
- `recorder.py`: `Recorder` (sounddevice, 16 кГц mono float32 в памяти, уровень сигнала, лимит длительности, запасной путь через родную частоту устройства + `resample_to_16k`), `list_input_devices`.
- `transcriber.py`: `Transcriber` (загрузка и прогрев модели, `transcribe`), чистые функции `check_audio`, `normalize_audio`, `segments_to_text`, `is_hallucination`, `postprocess`.
- `hotkey.py`: чистые `HotkeyMatcher` (toggle/hold, автоповтор, дебаунс), `HotkeyCapture` (запись комбинации в настройках), утилиты имён клавиш; `HotkeyListener` оборачивает `pynput.keyboard.Listener`.
- `paste.py`: всё про X11: активное окно, класс окна (`xprop WM_CLASS`), буфер (`xclip`), `paste_text` (сохранить буфер, вставить, вернуть фокус, нажать сочетание, восстановить буфер). Не зависит от Qt, команды подменяются через параметр `run`.
- `sounds.py`: сигналы начала и конца записи (синтезируются, без файлов).
- `engine.py`: `Engine(QObject)`: связывает состояние, запись, расшифровку, вставку; сигналы `stateChanged`, `textReady`, `notice`, `errorOccurred`.
- `app.py`: `ListnerApp`: собирает `Engine`, `MainWindow`, `Tray`, хоткей-слушатель, диалог настроек; применяет изменённую конфигурацию.
- `single.py`: защита от второго экземпляра (локальный сокет `listner-<uid>`, второй запуск просит первый показать окно).
- `autostart.py`: `~/.config/autostart/listner.desktop`; под AppImage использует `$APPIMAGE`.
- `ui/main_window.py`: окно (кнопка записи, поле текста, копировать/вставить/очистить, история, статус, уровень, подсказка про хоткей).
- `ui/settings.py`: диалог настроек (редактирует копию `Config`, захват комбинации).
- `ui/tray.py`: `QSystemTrayIcon` и меню.
- `ui/icons.py`: программные иконки состояний (цвет = состояние: зелёная IDLE, красная RECORDING, жёлтая LOADING/TRANSCRIBING, тёмно-красная ERROR).

Вне пакета: `scripts/` (сборка, установка, деплой, откат), `packaging/` (рецепт AppImage и иконка), `tests/`, `spike/` (исследовательские скрипты и `NOTES.md`), `docs/`.

## 4. Потоки

- **GUI-поток (Qt)**: все виджеты, `Engine.toggle/start_recording/stop_recording/cancel_recording`, `Recorder.start/stop`. Звук старта проигрывается блокирующе (около 0.1 с), чтобы микрофон не записал сигнал.
- **Поток pynput**: вызывает `HotkeyMatcher`; из него наружу уходят только `Signal.emit` у `_HotkeyBridge` (в `app.py`) и `SettingsDialog._captured`. Qt доставляет их в GUI-поток. Нельзя трогать виджеты и `Engine` напрямую из этого потока.
- **Поток `model-load`**: `Transcriber.load()` (скачивание при первом запуске, прогрев), затем `StateMachine.model_ready()`.
- **Поток `transcribe`**: `Engine._work`: проверка аудио, `Transcriber.transcribe`, вставка. Результат уходит сигналами (`textReady`, `notice`, `errorOccurred`); состояние возвращается в `IDLE` в `finally`.
- **Поток `paste`**: вставка по кнопке «Вставить в окно».
- **Аудио-поток PortAudio**: `Recorder._callback` (копит блоки, считает уровень, вызывает `on_limit` -> `Engine._limitHit` -> остановка в GUI-потоке).
- Таймеры Qt в `MainWindow`: 100 мс (таймер записи и уровень), 1000 мс (запоминание последнего чужого активного окна для кнопки «Вставить в окно»).

## 5. Состояния

`State`: `LOADING -> IDLE -> RECORDING -> TRANSCRIBING -> IDLE`, плюс `ERROR` (модель не загрузилась).

- `IDLE -> RECORDING`: `start_recording`. Из других состояний запрос игнорируется и показывается `notice` (кроме `ERROR`: попытка записи запускает `retry_load`).
- `RECORDING -> TRANSCRIBING`: `stop_recording`. `RECORDING -> IDLE`: `cancel_recording` или `abort_start` (микрофон не открылся).
- `TRANSCRIBING -> IDLE`: `finish_transcribing` (после вставки; пока идёт расшифровка, новые старты блокируются).
- `LOADING -> IDLE` (`model_ready`) или `LOADING -> ERROR` (`model_failed`); `ERROR -> LOADING` (`retry_load`).
- Любое изменение состояния вызывает `on_change`, `Engine` превращает его в сигнал `stateChanged`, на который подписаны окно и трей.

## 6. Хоткей

- Комбинация хранится строкой (`"ctrl+alt+space"`), имена клавиш нормализуются в `hotkey.canonical_name` (левый/правый модификатор равны; буквы русской раскладки отображаются в латинские).
- `toggle`: первое срабатывание начинает запись, следующее заканчивает. `hold`: нажатие начинает, отпускание любой клавиши комбинации заканчивает.
- Автоповтор X11 присылает повторные `press`: `HotkeyMatcher` держит флаг `_active` и дебаунс `release_debounce=0.05` с, чтобы пары release/press не вызывали повторов.
- Режим можно менять на лету: `HotkeyListener.configure(combo, mode)`; активное срабатывание завершается в том режиме, в котором началось.
- Нажатие не подавляется: приложение в фокусе тоже получит клавиши.
- Захват комбинации: `HotkeyListener.begin_capture(cb)` временно отключает матчер и собирает все нажатые клавиши до полного отпускания; `Esc` отменяет.

## 7. Расшифровка

- `Transcriber.load()` один раз при старте: `WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=...)` и прогрев тишиной (инициализация VAD). Модель берётся из `~/.cache/huggingface`, при первом запуске скачивается (около 500 МБ).
- Перед запуском: `check_audio` отсекает слишком короткие записи (`min_record_seconds`) и тишину (`min_peak`); `normalize_audio` усиливает тихую запись (не более 10 раз).
- Параметры вызова: `language`, `beam_size=5`, `vad_filter=True`, `condition_on_previous_text=False`, `initial_prompt` (подсказка про пунктуацию). `beam_size=1` оказался медленнее из-за повторных проходов с повышением температуры на шумных записях.
- `segments_to_text` выбрасывает сегменты с высокой `no_speech_prob` и низким `avg_logprob`, и типичные галлюцинации Whisper на тишине (`HALLUCINATION_PATTERNS`: «Продолжение следует», «Субтитры сделал...», «Спасибо за просмотр» и т.п.).

## 8. Вставка в активное окно

Реализация в `paste.paste_text`:
1. (если включено) запомнить текущий текстовый буфер (`xclip -o`);
2. положить результат в буфер (`xclip -i`);
3. `xdotool windowactivate --sync <wid>`: вернуть фокус окну, активному в момент старта записи (иначе `Ctrl+V` улетит туда, где сейчас фокус);
4. определить класс окна (`xprop -id <wid> WM_CLASS`) и выбрать `ctrl+v` либо `ctrl+shift+v` (терминалы из `Config.terminal_classes`);
5. `xdotool key --clearmodifiers <сочетание>` (без `--clearmodifiers` зажатые клавиши хоткея мешают);
6. вернуть прежний буфер (только если `restore_clipboard` включён и `auto_copy` выключен).

Нюансы: у этой версии `xdotool` нет `getwindowclassname`, поэтому используется `xprop`; `xclip` запускается с `stdout=DEVNULL`, иначе процесс-держатель буфера повесит `subprocess`; терминал внутри Cursor/VS Code не считается терминалом (там `Ctrl+Shift+V` открывает предпросмотр Markdown).

## 9. Конфигурация

`Config` (`config.py`) сохраняется в `~/.config/listner/config.json`; неизвестные ключи игнорируются, значения проходят `validate()`.

- Хоткей: `hotkey`, `hotkey_mode` (`toggle`/`hold`).
- Вывод: `auto_paste`, `auto_copy`, `restore_clipboard`, `append_separator`.
- Окно и система: `always_on_top`, `autostart`, `sounds`, `input_device` (имя устройства или `None`).
- Запись: `max_record_seconds`, `min_record_seconds`, `min_peak`.
- Whisper: `model`, `language`, `beam_size`, `cpu_threads`, `initial_prompt` (смена `model` и `cpu_threads` действует после перезапуска, остальное применяется сразу через `Engine.apply_config`).
- Прочее: `history_size`, `terminal_classes`.

Диалог настроек показывает только часть ключей; остальные правятся в JSON.

## 10. Куда лезть, чтобы...

- **Добавить настройку**: поле в `Config` (+ `validate()` при необходимости) -> виджет и чтение в `SettingsDialog.__init__`/`result_config` -> применение в `ListnerApp.apply_config` (и `Engine.apply_config`/`MainWindow.apply_config`, если нужно на лету) -> тест в `tests/test_config.py` или `tests/test_gui_smoke.py`.
- **Сменить модель или язык**: `Config.model`/`language` (по умолчанию в `config.py`); учитывать скорость на CPU (`spike/NOTES.md`).
- **Изменить поведение хоткея**: чистая логика в `HotkeyMatcher` (`hotkey.py`), покрыта `tests/test_hotkey.py`; не меняйте её без обновления тестов.
- **Изменить вставку или список терминалов**: `paste.py` и `Config.terminal_classes`; тесты `tests/test_paste.py` используют подмену `run`.
- **Добавить кнопку или поле в окно**: `MainWindow._build` и слоты в `ui/main_window.py`; логику записи/вставки не дублируйте, вызывайте методы `Engine`.
- **Изменить иконки трея и цвета состояний**: `ui/icons.py` (`_COLORS`); иконка приложения для меню: `packaging/icon/listner.svg`, затем `scripts/make_icon.py`.
- **Добавить новое состояние или переход**: `state.py` + реакции в `Engine`, `MainWindow._on_state`, `Tray.set_state`, `icons._COLORS`, тесты `tests/test_state.py`.
- **Фильтровать новые галлюцинации**: `HALLUCINATION_PATTERNS` в `transcriber.py` + тест в `tests/test_transcriber_helpers.py`.

## 11. Тесты

`.venv/bin/python -m pytest` (папка `tests/`, см. `pytest.ini`). Покрыто: машина состояний, конфиг, фильтры и проверки аудио, ресемплинг, логика хоткея (на синтетических событиях), команды вставки (подменённый `run`), автозапуск, версия и `--version`, дымовые тесты GUI (offscreen Qt), интеграционный тест модели на тишине и шуме (пропускается, если модель не скачана). Живые проверки (микрофон, трей, `xdotool`, хоткей) делаются вручную.

## 12. Упаковка, версии и деплой

- Версия: `listner/__version__` (SemVer), релизы помечаются тегами `vX.Y.Z`, история в `CHANGELOG.md`. `listner/_build_info.py` генерируется при сборке (хэш коммита, дата, признак незакоммиченных правок) и в git не хранится.
- Сборка: `scripts/build_appimage.sh` собирает `dist/Listner-<версия>-x86_64.AppImage` через `python-appimage` (рецепт в `packaging/appimage/`, зависимости из `pyproject.toml`). В `AppRun` Python запускается с `-I`, чтобы не импортировать код из текущей папки.
- Установка: `scripts/install.sh` копирует AppImage в `/opt/Listner.AppImage` (нужен sudo) и ставит иконку и ярлык меню (`~/.local/share/applications/listner.desktop`).
- `scripts/deploy.sh`: если с последнего тега менялись только docs/тесты/tooling — коммит + push, без новой версии и без AppImage. Если затронуты `listner/`, `packaging/`, `pyproject.toml` и т.п. — полный цикл (тесты, версия, тег, сборка, GitHub Release, `/opt`). `--force` принудительно полный релиз. В релизе: `Listner-<версия>-x86_64.AppImage` и стабильное `Listner-x86_64.AppImage`. Бинарник в git не коммитится. Откат: `scripts/rollback.sh`, состояние: `scripts/versions.sh`.
- Зависимости: `requirements.txt` (рантайм), `requirements-dev.txt` (+ pytest); dev-окружение `.venv`, окружение сборки `.venv-build` (только `python-appimage`).

## 13. Грабли

- Автоповтор клавиш в `pynput` (повторные `press`, лишние пары release/press): не упрощайте `HotkeyMatcher`.
- Фокус: кнопка в окне Listner забирает фокус, поэтому «куда вставлять» определяется в момент старта записи, а для кнопки «Вставить в окно» берётся последнее чужое активное окно (`MainWindow._last_foreign`).
- Whisper на тишине и шуме придумывает фразы: не отключайте VAD, `check_audio` и фильтр.
- `python -m listner` добавляет текущую папку в `sys.path`: в AppRun используется `-I`.
- Сигналы Qt: из чужих потоков допустим только `emit`; вызовы виджетов из потоков приводят к крашам.
- `xclip` без `stdout=DEVNULL` подвешивает `subprocess`; `pytest` подхватывает `spike/*.py`, если убрать `testpaths = tests`.
- Два экземпляра (из исходников и AppImage) одновременно не запустятся: общий сокет single-instance.
