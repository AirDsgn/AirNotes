# AirNotes · сторонние компоненты

[Тексты лицензий, уведомления и изменения библиотек](licenses/editor.txt) извлечены из исходного AirNotes.html и включены в архивы для каждой платформы. Авторская лицензия MIT не изменяет условия этих компонентов.

| Компонент | Назначение | Условия и исходники |
|---|---|---|
| FFmpeg.wasm, @ffmpeg/core 0.12.10 | Кодирование и обработка медиа в Web Worker | GPL-2.0-or-later. [Исходники и скрипты сборки](https://github.com/ffmpegwasm/ffmpeg.wasm/tree/v0.12.10), [ядро](https://github.com/ffmpegwasm/ffmpeg.wasm-core) |
| Mediabunny 1.66.5 | Чтение и запись медиаконтейнеров | MPL-2.0. [Проект](https://github.com/Vanilagy/mediabunny), описание изменений в лицензиях редактора |
| Inter | Интерфейс | SIL OFL 1.1 |
| DejaVu Sans Bold | Титры | Лицензия шрифтов DejaVu, включая условия Bitstream Vera |

Сборщик tools/prepare.py объединяет шаблон original/editor.html, оригинальное ядро FFmpeg из original/ffmpeg.wasm.gz и модули из src/ в автономный original/AirNotes.html. Тот же HTML извлекается через справку настольной версии. Бинарный код ядра FFmpeg при упаковке не изменяется. В `tools/browser/` находятся скрипты для передачи данных, кэширования и обработки в веб-воркерах.

## Оболочка приложения

Код приложения распространяется по [лицензии MIT](LICENSE). Условия сторонних компонентов сохраняются. В состав программы запуска входят [стандартная библиотека Go](licenses/go.txt), [PureGo](licenses/purego.txt), [godbus](licenses/dbus.txt) и [golang.org/x/sys](licenses/sys.txt). В [go.sum](runtime/go.sum) зафиксированы контрольные суммы зависимостей. Генератор Windows-ресурсов go-winres используется при сборке.


## Windows Desktop

- [go-webview2](https://pkg.go.dev/github.com/wailsapp/go-webview2@v1.0.23) и загрузчик WebView2. См. [лицензию библиотеки](licenses/go-webview2.txt) и [условия загрузчика](licenses/webviewloader.txt). Установленная в системе среда Microsoft Edge WebView2 поставляется Microsoft отдельно.
- Редакция Desktop запускает отдельный неизменённый процесс `ffmpeg.exe` версии 7.1, полученный из [imageio-ffmpeg 0.6.0](https://pypi.org/project/imageio-ffmpeg/0.6.0/). [GPLv3](licenses/ffmpeg-gpl3.txt) · [исходники FFmpeg 7.1](https://ffmpeg.org/releases/ffmpeg-7.1.tar.xz) · [сборка 7.1 Essentials от Gyan](https://www.gyan.dev/ffmpeg/builds/) · [пакет и скрипты imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg/tree/v0.6.0). Конфигурацию конкретной копии показывает `ffmpeg.exe -buildconf`. В `tools/native_tools.py` закреплены контрольные суммы пакета и программы. Для повторного распространения учитывайте условия всех включённых в FFmpeg библиотек.
