# Плагины ONLYOFFICE в LibreOffice

**Plugin Host** — одно расширение LibreOffice (`.oxt`) для запуска существующих веб-плагинов ONLYOFFICE без изменения их кода. Оно рассчитано на Linux x86_64. Ниже — как запустить расширение в Calc и проверить на документе, что делает плагин.

## Как это работает

Боковая панель LibreOffice открывает интерфейс плагина в отдельном окне **Plugin Host** на базе WebKitGTK. Кнопки и формы остаются оригинальными. Хост реализует часть API ONLYOFFICE: команды JavaScript выполняются в QuickJS-ng, а поддерживаемые операции передаются через UNO документу Writer или Calc, из которого открыт плагин.

Совместимость проверяется для конкретного действия и сборки расширения. Например, для Text Highlighter в Writer проверено, что **Apply** меняет подсветку только у выбранного из двух одинаковых слов, а **Revert** возвращает исходный цвет и сохраняет предыдущую правку. Этот сценарий проверен на сборке-кандидате `622897dc…` с LibreOffice 25.2.3.2 и 25.8.7.3. [Результаты по сборкам и ограничения](docs/RESULTS.md#writer-text-highlighter-physical-apply-and-revert-on-a-selected-span).

<a id="status"></a>

## Быстрый запуск в Calc

Понадобятся LibreOffice **7.6 или новее**, Python 3 и пакет расширения. Поместите готовый пакет в `dist/pluginhost-linux_x86_64.oxt` или укажите путь к нему через `PH_OXT`. Если пакета ещё нет, см. [инструкцию по сборке для Linux](docs/LINUX_BUILD.md). Сам LibreOffice пересобирать не нужно.

1. Из корня репозитория запустите команду, указав каталог `program` своей установки LibreOffice:

   ```sh
   LO_PROGRAM=/usr/lib/libreoffice/program ./run-calc.sh
   ```

2. Если появится окно приветствия, закройте его. В правой боковой панели Calc нажмите **Plugin Host**.
3. В отдельном окне откроется **Hello** — тестовый плагин из репозитория. Чтобы попробовать действие на ячейках, запустите один из примеров ниже.

При первом запуске скрипт устанавливает OXT в отдельный профиль. Для повторного запуска с уже установленной версией используйте `PH_INSTALL=0`: исходный OXT тогда не нужен, а установленная копия не обновляется. Если задавали `PH_PROFILE_DIR`, укажите тот же каталог. Перед переустановкой или выбором другого плагина закройте LibreOffice, запущенный с этим профилем.

```sh
PH_INSTALL=0 LO_PROGRAM=/usr/lib/libreoffice/program ./run-calc.sh
```

## Примеры для Calc

Для каждого примера откройте тестовую таблицу. `PLUGINHOST_PLUGIN` — имя каталога плагина, а `PLUGINHOST_PLUGINS_DIR` — путь к **родительскому** каталогу. Плагины из примеров не входят в пакет расширения.

### Date Picker: вставить дату и отменить вставку

Возьмите каталог `sdkjs-plugins/content` из [проверенной версии коллекции ONLYOFFICE](https://github.com/ONLYOFFICE/onlyoffice.github.io/tree/82f3349aaa9d6baa7201a4bf309d0763afd23cb8/sdkjs-plugins/content). Подставьте локальный путь к нему:

```sh
PLUGINHOST_PLUGIN=datepicker PLUGINHOST_PLUGINS_DIR=/path/to/sdkjs-plugins/content \
  LO_PROGRAM=/usr/lib/libreoffice/program ./run-calc.sh
```

Выделите несколько ячеек, откройте **Plugin Host** и нажмите **Insert date**. В выделенных ячейках появится дата. Если флажок **Keep cell formatting** снят, плагин удаляет исходное оформление и примечания этих ячеек. Одно нажатие **Ctrl+Z** в Calc восстанавливает прежнее содержимое и оформление.

### Chinese Formatter: изменить ширину знаков препинания

Используйте то же расширение и тот же каталог коллекции:

```sh
PLUGINHOST_PLUGIN=chineseautoformattool PLUGINHOST_PLUGINS_DIR=/path/to/sdkjs-plugins/content \
  LO_PROGRAM=/usr/lib/libreoffice/program ./run-calc.sh
```

Введите в ячейку `你好,世界!`, выделите её, откройте **Plugin Host** и нажмите **Force Full-width**. Текст станет `你好，世界！`; **Ctrl+Z** в Calc вернёт исходный вариант. Для обратного преобразования используйте **Force Half-width**. Выделяйте только обычный текст: если хотя бы один знак изменится, плагин запишет значения во весь диапазон и может заменить формулу её результатом.

Чтобы сохранить обычные запятые, откройте **Settings**, снимите флажок **Comma** и нажмите **Save**. Теперь **Force Full-width** преобразует `你好,世界!` в `你好,世界！`. **Escape** закрывает настройки, а **Enter** снова открывает их, когда фокус на кнопке **Settings**. Открытие и закрытие без изменений не затрагивает таблицу и историю отмены. Если сохранить ODS до открытия плагина, настройка сохраняется при повторном открытии того же файла с тем же профилем и каталогом данных плагина. [Подробности проверки](docs/RESULTS.md#calc-chinese-formatter-settings).

### Add comment: добавить примечание к ячейке

Для этого примера нужен [другой репозиторий ONLYOFFICE](https://github.com/ONLYOFFICE/sdkjs-plugins/tree/06c4b858e6f1f49b27257c707f0bf71884e141d5/example_add_comment_in_cell). Укажите каталог, **содержащий** `example_add_comment_in_cell`:

```sh
PLUGINHOST_PLUGIN=example_add_comment_in_cell PLUGINHOST_PLUGINS_DIR=/path/to/sdkjs-plugins \
  LO_PROGRAM=/usr/lib/libreoffice/program ./run-calc.sh
```

Выделите **одну ячейку без примечания**, откройте **Plugin Host**, введите текст и нажмите **Add comment**. Появится примечание, а значение ячейки останется прежним. **Ctrl+Z** удалит примечание. Если выделено несколько ячеек или у ячейки уже есть примечание, хост отклонит операцию.

## Документация и тесты

- [Текущий план для Linux](docs/PLAN_NEXT.md), [матрица проверок](docs/TEST_MATRIX_LINUX_MACOS.md) и [результаты испытаний](docs/RESULTS.md).
- [Журнал решений](docs/DECISION_LOG.md) и [архитектурные решения](docs/adr/), включая политику разрешений и правила сопоставления API.
- [План поддержки API](docs/PLAN_FULL_API.md) и [состояние работ, не требующих сборки](docs/FULL_API_STATUS.md).
- [Сборка для Linux](docs/LINUX_BUILD.md), [первый запуск для разработчиков](docs/LINUX_AGENT_PROMPT.md) и [запуск тестов без графического интерфейса](docs/TEST_RUNNER.md).
- [История технического обзора](docs/REVIEW_2026-11-28.md).

Для проверки JavaScript-части достаточно Node.js. Выполните из корня репозитория:

```sh
node tests/test_runtime.js
node tests/test_api_shim.js
```

Эти тесты проверяют JavaScript. Для проверки C++ и UNO нужно выполнить действие в LibreOffice и сверить результат в документе.

## Авторы и лицензия

Авторы Plugin Host: **er77** и **AI agents** (ИИ-агенты). У подключаемых плагинов ONLYOFFICE свои авторы.

Лицензия расширения — **AGPL-3.0**. См. [текст лицензии](LICENSE) и [пояснения](docs/LICENSING.md).
