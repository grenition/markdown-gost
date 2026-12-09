# Скриншот-тесты

Скриншот-тесты проверяют рендеринг перед merge. При падении остановите
автоматизированную отладку и передайте пользователю список упавших кейсов
и путь к `tests/screenshot/_report.pdf` для ручного разбора. См.
[правила проекта](../../AGENTS.md).

## Запуск

```bash
make test-screenshot
make test-html-calibration
```

DOCX/PDF-тестам нужны запущенный unoserver и Poppler (`pdftoppm`).
`make test-in-docker` запускает тесты со встроенным unoserver. HTML-проверки
используют сохранённые `expected.pdf` и требуют Chromium
(`poetry run playwright install chromium`) и Poppler.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `UNOSERVER_HOST` | `127.0.0.1` | Хост unoserver |
| `UNOSERVER_PORT` | `2003` | Порт XML-RPC |
| `MARKDOWN_GOST_SKIP_IF_NO_UNOSERVER` | `1` | При `0` недоступность unoserver приводит к ошибке DOCX/PDF-тестов |
| `MARKDOWN_GOST_HTML_STRICT_RUNTIME` | `0` | При `1` отсутствие среды HTML-рендера приводит к ошибке HTML-тестов в pytest |
| `MARKDOWN_GOST_HTML_STRICT_PIXELS` | `0` | При `1` превышение пиксельного допуска приводит к ошибке HTML-теста, если кейс не переопределяет этот режим |

## Структура кейса

Каждый каталог с `case.md` содержит `config.yaml` и эталон `expected.pdf`.
Параметры сравнения можно переопределить в `meta.yaml`.

```yaml
tolerance_pixels: 50
dpi: 100
validate_docx: true
html_enabled: true
html_tolerance_pixels: 500
html_dpi: 100
html_strict_pixels: false
```

Первые три значения совпадают со значениями по умолчанию для DOCX/PDF.
HTML включён по умолчанию только для базовых кейсов. Порог
`html_tolerance_pixels` наследует порог сравнения PDF в pytest, а
`html_dpi` наследует `dpi`. Используйте `html_enabled: false` для длинных
таблиц или листингов, если их разбиение на страницы ещё не поддерживается
в HTML. Причину можно указать в `html_known_broken`.

## Сравнение и отчёт

Для DOCX/PDF тест вызывает
`markdown-gost convert case.md -o actual.docx --config config.yaml` и
преобразует результат в PDF через unoserver. Обе версии PDF
растрируются, после чего Pillow сравнивает страницы попиксельно.
Несовпадение числа страниц или превышение `tolerance_pixels` на любой
странице приводит к ошибке.

Если включено `validate_docx`, тест также проверяет, что DOCX открывается
через `python-docx`, что XML корректен и что внутренние связи указывают на
существующие части пакета. Ошибка валидации блокирует кейс. Переменная
`MARKDOWN_GOST_DOCX_XSD=1` выдаёт предупреждение `docx.xsd.unavailable`,
поскольку в репозитории нет схем OOXML.

Тест HTML-превью сравнивает снимки Chromium с тем же `expected.pdf`.
Несовпадение числа страниц и ошибки рендера приводят к падению теста.
Попиксельные расхождения по умолчанию попадают только в отчёт.
`html_strict_pixels: true` включает строгий режим для конкретного кейса.

В `_report.pdf` входят страницы сравнения с эталоном, текущим результатом
и красной маской расхождений. Для ошибок валидации или несовпадения числа
страниц без попиксельного сравнения отчёт включает сводку. PNG для DOCX/PDF находятся в
`_artifacts/<case>/page_NNN/`, для HTML в `_artifacts/<case>/html/page_NNN/`.
Каталог артефактов и отчёт исключены из Git.

## Калибровка HTML

`make test-html-calibration` сравнивает расположение тёмных пикселей с
допуском в один пиксель для сглаживания. Порог метрики рассчитывается как
`reference * (1 + relative) + absolute` для общей метрики, отдельных
кейсов и худших страниц. Потеря кейса, несовпадение числа страниц или
размера изображения страницы считаются ошибками.

Результаты включают эталон, текущий снимок, точную и калиброванную разницу
для каждой страницы. Сводки `summary.json` и `summary.md` записываются в
`tests/screenshot/_artifacts/html-calibration/`. Для диагностики без
сравнения с порогами запустите

```bash
poetry run python tests/screenshot/html_calibration.py --report-only
poetry run python tests/screenshot/html_calibration.py --case 04-lists --report-only
```

## Обновление эталонов

Обновляйте эталоны только для намеренного изменения рендера после ручной
проверки изображений. `make screenshot-baseline` перезаписывает
`expected.pdf` всех запущенных кейсов. Для одного кейса передайте его имя
через `-k`.

```bash
MARKDOWN_GOST_UPDATE_BASELINES=1 poetry run pytest tests/screenshot -v -k my-case
```

При первом запуске PDF-тест создаёт отсутствующий эталон и пропускает
сравнение. Перед коммитом проверьте каждый созданный или изменённый
эталон. Для изменения `html-calibration-reference.json` сначала
просмотрите результаты полного запуска с `--report-only`. Затем запустите
`tests/screenshot/update_html_calibration_reference.py` через Python для
просмотра изменений и добавьте `--yes` после проверки.
