# AirNotes

Локальные доски для заметок, изображений и видео. На одной странице можно собрать референсы, привязать комментарий к моменту ролика и подготовить монтаж для публикации.

[Скачать готовую версию](#скачать-готовую-версию) · [Запуск из исходного кода](#запуск-из-исходного-кода) · [Сборки](https://github.com/AirDsgn/AirNotes/actions/workflows/release.yml) · [Сайт автора](https://uiairat.ru)

![Видео на доске и связанная заметка](docs/screenshots/video.png)

## Возможности

- Доски с несколькими страницами, свободным расположением, слоями, группами, фреймами, связями и поиском.
- Заметки с форматированием и списками дел, изображения, аудиозаписи, видео, метки времени и главы.
- Видеоредактор с несколькими дорожками, обрезкой, цветокоррекцией, текстом и субтитрами. Отдельные инструменты для конвертации и сжатия.
- Автосохранение в локальном профиле. Доски с медиа можно переносить в файле `.airnotes`, видеопроекты в `.airvideo`.
- Экспорт видимой области и объектов в SVG, PNG и GIF. При экспорте нескольких объектов можно выбрать отдельные файлы в ZIP или одну анимацию.

## Названия и GIF

Дважды щёлкните по подписи фрейма на холсте или по имени в слоях. Для выделенного объекта работает **F2**. Нажмите **Enter** или щёлкните вне поля, чтобы сохранить имя. **Esc** возвращает прежнее значение. Изменение входит в историю доски.

Откройте меню объекта и выберите **Экспорт**. Файл получит имя объекта и расширение выбранного формата. Запрещённые символы заменяются на подчёркивания. Внутри ZIP совпавшие имена получают номера, например `Эскиз.gif` и `Эскиз (2).gif`. Переименование не затрагивает оригинал на диске.

| Материал | Результат |
| --- | --- |
| Статичный объект или фрейм | Один кадр, до 4096 пикселей по длинной стороне. GIF сохраняет однобитную прозрачность. |
| Несколько выделенных объектов | Пункт «Анимация из выделенных». Порядок задаётся выделением, частота выбирается от 1 до 30 кадров/с. Повтор можно отключить. |
| Ролик или монтаж | Выберите GIF в конвертере или видеоредакторе. До 960 пикселей по длинной стороне, до 15 кадров/с, по кругу, без звука. |

При сборке GIF первый проход FFmpeg создаёт общую палитру. Второй применяет её с дизерингом Sierra. В Web работает локальный WebAssembly-модуль в отдельном потоке. На Windows Desktop для поддерживаемых файлов сначала используется комплектный FFmpeg. Готовые GIF сохраняются с исходными задержками и палитрами.

![Экспорт последовательности в GIF](docs/screenshots/animation.png)

## Скачать готовую версию

[Все релизы и контрольные суммы](https://github.com/AirDsgn/AirNotes/releases) · [Быстрый старт](QUICKSTART.md) · [Windows Desktop](desktop/README.md)

| Редакция | Скачать из последнего релиза | Запуск после распаковки |
| --- | --- | --- |
| **Windows Desktop** | [x64](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes-Windows-Desktop.zip) · [ARM64](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes-Windows-Desktop-ARM64.zip) | Оставьте `ffmpeg.exe` рядом с `AirNotes.exe`. Запустите `AirNotes.exe`. |
| Web / Localhost · Windows | [x64](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes-Windows.zip) · [ARM64](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes-Windows-ARM64.zip) | `AirNotes.exe` откроет редактор в системном браузере. Для остановки сервера используйте меню в трее. |
| Web / Localhost · macOS | [Intel и Apple Silicon](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes-macOS.zip) | Перенесите `AirNotes.app` в «Программы» и откройте его. |
| Web / Localhost · Linux | [x64](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes-Linux.tar.gz) · [ARM64](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes-Linux-ARM64.tar.gz) | Откройте `AirNotes` или запустите `./AirNotes`. |
| Один файл | [AirNotes.html](https://github.com/AirDsgn/AirNotes/releases/latest/download/AirNotes.html) | Откройте файл в актуальном Chrome или Edge. Доступность функций хранения и медиа зависит от браузера. |

В готовых сборках Python, Go и Node.js не требуются. **Windows Desktop** работает в отдельном окне WebView2 со значком на панели задач. Web / Localhost открывает привычный браузер на локальном адресе `http://localhost:38421/` и при занятом порте выбирает свободный. В файле `AirNotes/port.txt` внутри каталога настроек ОС сохраняется выбранный порт.

**Первый запуск.** Проверьте сумму архива по SHA256SUMS из того же релиза. У Windows-сборок нет подписи издателя. Если Windows SmartScreen показывает предупреждение и источник проверен, выберите «Подробнее» → «Выполнить в любом случае». У macOS-приложения локальная подпись без нотариального заверения. При блокировке проверенного приложения откройте «Системные настройки» → «Конфиденциальность и безопасность» → «Всё равно открыть». Глобально отключать защиту не нужно.

## Данные и производительность

Редактор сохраняет доски в IndexedDB. Профили Web, Desktop и автономного HTML независимы. Перед сменой редакции сохраните нужные доски и видеопроекты в их переносимых форматах. Для связанных файлов сохраняйте доступ к оригиналам. Для обычной работы с досками интернет не нужен. Некоторые дополнительные модели загружаются отдельно по вашему выбору.

Клиент использует WebCodecs, WebGL 2, Web Workers и FFmpeg.wasm. Web-сборка загружает кодеки по мере необходимости, повторно использует скомпилированный модуль и вычисляет цветовые таблицы в рабочем потоке. Для совместимого H.264 в Desktop проверяется реальная запись через NVENC, QSV и AMF с резервным libx264. На CPU цветовые таблицы обрабатывает SIMD-путь редактора, если доступны WebCodecs.

## Запуск из исходного кода

Понадобятся Python 3.10+ и Go 1.25+. Для проверок и сборки релизов нужен Node.js 22+. Для первой сборки нужен доступ к реестру Go, для Desktop также нужен pip. Запускайте команды из корня проекта.

| Платформа | Команда |
| --- | --- |
| Windows Desktop | `.\start-desktop.bat` |
| Windows Web / Localhost | `.\start.bat` |
| macOS Web / Localhost | `sh ./start.command` |
| Linux Web / Localhost | `sh ./start.sh` |

На Windows требуется [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) для Desktop. На ARM64 используйте Windows 11 с поддержкой приложений x64 для комплектного FFmpeg. Само окно и сервер ARM64 работают нативно.

Однофайловая версия создаётся при сборке в `original/AirNotes.html`. Для отдельной генерации выполните `python3 tools/prepare.py`.

**Сборка релиза.** Команда `python3 tools/build.py --release` собирает Web / Localhost для системы запуска. Для Windows используйте `py -3 tools/build.py --release`, для Windows Desktop добавьте `--desktop`. В `dist/release/` появятся архивы. Команда `benchmark_windows_gpu.bat` из Desktop проверяет реальный кодировщик на 30 синтетических кадрах Full HD и сохраняет результат в `%LOCALAPPDATA%/AirDsgn/AirNotes/benchmark.txt`.

[Release workflow](https://github.com/AirDsgn/AirNotes/actions/workflows/release.yml) запускается при отправке тега `v*` или вручную через **Run workflow** для `main`. Коммит с маркером `[release]` в `main` также запрашивает сборку текущей версии `v2.0.1`. Для следующей версии обновите версию в приложении и workflow. Задание сверяет цель существующего тега и отказывается переносить его на другой коммит.

## Устройство проекта

| Каталог | Назначение |
| --- | --- |
| `src/app.js`, `src/ui/`, `src/export/` и `styles/` | Общий редактор, переименование, информация о продукте, GIF и ZIP |
| `original/` | HTML-шаблон с интерфейсом и встроенными библиотеками, сжатое ядро FFmpeg |
| `tools/prepare.py`, `tools/browser/` | Сборка автономного HTML и оптимизированной версии для локального сервера |
| `runtime/` | Локальный HTTP-сервер и системные значки Windows, macOS и Linux на Go |
| `desktop/` | Окно Win32, WebView2, открытие внешних ссылок и нативное кодирование |
| `tests/` | Проверки досок, видеоредактора, LUT, переименования, GIF и загрузки ресурсов |

### Проверка

Для интерфейсных тестов установите Python-пакеты `playwright` и `pillow` и браузер командой `python -m playwright install chromium`. Для видеотестов нужны локальные FFmpeg и ffprobe, а также Chromium с H.264. Переменная `CHROMIUM` позволяет указать путь к браузеру.

```sh
python3 tools/build.py --check
node tests/grade.cjs
python3 tests/smoke.py
python3 tests/rename.py
python3 tests/about.py --html original/AirNotes.html
python3 tests/gif_video.py
```

Для отдельного теста обработчика Desktop используйте `python3 tools/build.py --desktop --os linux --check` на Linux или `py -3 tools/build.py --desktop --check` на Windows. Затем запустите `tests/rename.py` и `tests/gif_video.py` с ключом `--desktop`. В Linux тест использует Chromium и тот же обработчик медиа. Окно Win32 проверяется на Windows командой `AirNotes.exe --window-check`. Оба варианта должны быть собраны до запуска `tests/benchmark_short.py`.

## О продукте / Автор

**AirNotes 2.0.1** · Автор — [Айрат](https://uiairat.ru) ([uiairat.ru](https://uiairat.ru)). Продукт создан с помощью **Astra 6.2–6.3**.

На главном экране наведите указатель на значок «О продукте» или закрепите карточку щелчком. Закройте её клавишей Esc или щелчком вне карточки. В Desktop сайт автора откроется в системном браузере.

[Лицензия MIT](LICENSE) · [Сторонние компоненты и условия распространения](THIRD_PARTY.md)
