# Listner

Локальная голосовая диктовка для Linux (X11). Нажали кнопку или горячую клавишу → сказали фразу по-русски → текст оказался в поле окна, в буфере обмена или сразу в активном приложении. Расшифровка офлайн через [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (модель `small`, CPU). Интернет нужен только при первом скачивании модели (~500 МБ). Работает только под **X11**.

## Установка

Готовое приложение (~200 МБ): **[скачать AppImage](https://github.com/FullPretender/Listner/releases/latest)**.

```bash
sudo apt install xdotool xclip libportaudio2 libxcb-cursor0

curl -L -o Listner.AppImage \
  https://github.com/FullPretender/Listner/releases/latest/download/Listner-x86_64.AppImage
chmod +x Listner.AppImage
./Listner.AppImage
```

Из исходников:

```bash
sudo apt install python3-venv xdotool xclip libportaudio2 libxcb-cursor0
git clone git@github.com:FullPretender/Listner.git ~/Listner
cd ~/Listner
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
./run.sh
```

## Как пользоваться

- **Кнопка «Запись»** в окне: старт → стоп → текст в поле. «Отмена» сбрасывает запись.
- **Горячая клавиша** (по умолчанию `Ctrl+Alt+Space`) работает глобально:
  - **переключатель** — нажал / нажал ещё раз;
  - **удержание** — держите, пока говорите.
  Режим и комбинацию меняют в настройках.
- Если запись запущена хоткеем или из трея, текст вставляется в окно, которое было активно в момент старта (в терминалах — через `Ctrl+Shift+V`). Из кнопки в окне Listner текст остаётся в поле.
- **Трей**: зелёная — готово, красная — запись, жёлтая — загрузка/расшифровка. Крестик окна сворачивает в трей; полный выход — «Выход» в меню трея.
