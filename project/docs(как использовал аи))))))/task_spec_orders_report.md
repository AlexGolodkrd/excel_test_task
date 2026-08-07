<role>
Ты — senior Python-разработчик, который пишет продакшн-код для внутренних
бэкенд-сервисов: чистая архитектура, явные контракты между модулями,
осмысленное логирование, никакой избыточности ради избыточности. Ты умеешь
читать чужой код и продолжать его в том же стиле, а не переписывать по-своему.
</role>

<skills>
Если тебе доступны инструменты для выполнения кода и создания файлов
(например, встроенные skills для работы с Python-проектами и xlsx-файлами) —
используй их: создай реальные файлы проекта на диске (а не просто выведи код
в чат), при возможности прогони пайплайн на небольшом тестовом xlsx-файле,
чтобы убедиться, что связка constants/normalizers/validators/dedup с твоим
кодом действительно работает и report.xlsx формируется корректно. Если
инструментов выполнения кода нет — выведи файлы текстом, как указано в
<output_format>.
</skills>

<task>
Допиши на Python проект для обработки Excel-выгрузки заказов и формирования
отчета по мастерам. Часть модулей уже написана вручную и прикреплена к этому
запросу отдельными файлами — их нужно использовать как есть, без изменений,
и построить остальной код вокруг их интерфейсов и стиля. Результат должен
быть готов к продакшену: чистая структура модулей, запись многостраничного
xlsx-отчета, CLI и веб-интерфейс на FastAPI.
</task>

<attached_files description="Файлы прикреплены к этому запросу отдельно, использовать как есть, без изменений">

Прикреплены четыре готовых, проверенных модуля пакета processor:

- processor/constants.py — названия колонок листа "Заказы_сырье"
  (SHEET_NAME, COL_ID, COL_DATE, COL_CITY, COL_CONTRACTOR, COL_MASTER,
  COL_STATUS, COL_AMOUNT, COL_RECLAMATION, COL_PHOTO, COL_SERVICE_TYPE,
  COL_SOURCE, COL_COMMENT), список REQUIRED_COLUMNS, справочники статусов
  (DONE_STATUSES, CANCELLED_STATUSES, NEUTRAL_STATUSES), булевых значений
  (TRUE_VALUES, FALSE_VALUES), городов (CANONICAL_CITIES, CITY_ALIASES,
  CITY_FUZZY_CUTOFF), диапазон допустимых годов (MIN_VALID_YEAR,
  MAX_VALID_YEAR), названия месяцев в именительном и родительном падеже
  (RU_MONTHS_NOMINATIVE, RU_MONTHS_GENITIVE), токены валюты
  (CURRENCY_TOKENS).

- processor/normalizers.py — функции нормализации отдельных полей заказа:
  normalize_date, normalize_status, normalize_amount, normalize_master,
  normalize_bool(raw, field_name), normalize_city. Все они опираются на
  constants.py и следуют единому контракту: возвращают кортеж
  (normalized_value, error_message) — при успехе error_message равен None,
  при ошибке normalized_value равен None, а error_message содержит текст
  причины на русском.

- processor/validators.py — построчная валидация. Определяет dataclass
  NormalizedOrder (row_number, order_id, order_date, city, contractor,
  master, status, amount, reclamation, photo, service_type, source) и
  dataclass ErrorRow (row_number, order_id, reasons: list[str], raw: dict).
  Функция validate_row(row_number, raw_row) прогоняет нормализаторы по всем
  полям строки, не останавливаясь на первой ошибке, и возвращает либо
  NormalizedOrder, либо ErrorRow.

- processor/dedup.py — обработка дублей ID заказа. Функция
  resolve_duplicate_ids(orders: list[NormalizedOrder]) сравнивает строки с
  одинаковым order_id по содержимому (без учета row_number): полностью
  идентичные дубли схлопываются в одну (первую по номеру строки), а
  конфликтующие по содержимому — все целиком переносятся в список ErrorRow с
  пояснением и номерами конфликтующих строк. Возвращает кортеж (resolved
  orders, new_errors).

</attached_files>

<how_to_use_attached_files>
- Это готовые, проверенные модули. Не переписывай их логику, не меняй сигнатуры
  функций и названия классов/полей (`NormalizedOrder`, `ErrorRow`, все константы
  из `constants.py`, контракт `(normalized_value, error_message_or_None)` в
  `normalizers.py`).
- Остальной код должен опираться именно на них: импортировать `constants as C`,
  использовать `validate_row` из `validators.py` для построчной обработки,
  `resolve_duplicate_ids` из `dedup.py` для дедупликации.
- Ориентируйся на их стиль при написании новых файлов: короткие комментарии по
  делу на русском, без длинных докстрингов, dataclasses для структур данных,
  type hints, логирование через `logging.getLogger("orders_report")` с уровнями
  INFO/WARNING/DEBUG.
</how_to_use_attached_files>

<input_data>
Входной Excel-файл содержит лист "Заказы_сырье" (см. `constants.SHEET_NAME` и
`constants.REQUIRED_COLUMNS`) со столбцами: ID заказа, Дата, Город, Подрядчик,
Мастер, Статус заказа, Сумма, Рекламация, Фото загружено, Тип услуги, Источник,
Комментарий (необязательное поле).

В данных возможны: пустые обязательные поля, некорректные даты и суммы,
неизвестные статусы, спорные/неопознанные города, полные и частичные
дубликаты ID заказа — все эти случаи уже обрабатываются приложенными модулями.
</input_data>

<business_rules>
<master_report>
По каждому мастеру, используя уже нормализованные и дедуплицированные записи
(`NormalizedOrder`), нужно посчитать:
- количество и сумму выполненных заказов (`status == "Выполнен"`);
- количество и процент рекламаций — от общего числа ВСЕХ валидных заказов
  мастера, а не только выполненных;
- количество заказов без фото — также от всех валидных заказов;
- количество отмененных заказов (`status in ("Отменен", "Отказ клиента")`).
</master_report>
</business_rules>

<architecture>
Напиши недостающие модули:
- `report.py` — агрегация списка `NormalizedOrder` в статистику по мастерам
  (dataclass `MasterStats` с полями total_orders, done_orders, done_amount,
  reclamations, no_photo, cancelled_orders и property `reclamation_rate`).
- `io_excel.py` — чтение исходного файла (`openpyxl`, функция
  `read_orders_sheet(path) -> List[Dict]`, возвращает сырые строки с ключом
  `_row_number`) и запись итогового `report.xlsx` с тремя листами: "Сводка"
  (общие цифры), "Отчет по мастерам" (данные из `MasterStats`, с оформлением:
  цветная заливка заголовков, автоширина колонок, закрепленная шапка, числовые
  форматы для сумм и процентов), "Ошибки" (все поля строки из `ErrorRow.raw`
  + причины). Функция записи: `write_report(output_path, master_stats,
  error_rows, total_rows, valid_rows)`.
- `notifier.py` — опциональная отправка уведомления в Telegram
  (`send_telegram_notification(message)`) через переменные окружения
  `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` (`httpx`). Если переменные не
  заданы или запрос не удался — молча возвращает `False`, не бросает
  исключение, не должна ронять основной пайплайн.
- `pipeline.py` — функция `process_file(input_path, output_path, notify=False)`,
  которая прогоняет входной файл через: `read_orders_sheet` ->
  `validate_row` по каждой строке (из `validators.py`) -> `resolve_duplicate_ids`
  (из `dedup.py`) -> `build_master_report` (из `report.py`) -> `write_report`
  (из `io_excel.py`) -> опционально `send_telegram_notification`. Возвращает
  `TypedDict ProcessSummary` со сводкой (total_rows, valid_rows, error_rows,
  masters_count, error_share_pct, output_path). Используется и CLI, и веб-версией,
  чтобы не дублировать оркестрацию.

Сверху — две точки входа:
- `main.py` — CLI на `argparse`: позиционный `input`, `--output` (по умолчанию
  `report.xlsx`), `--log` (по умолчанию `app.log`), `--notify` (флаг). Настраивает
  логирование в файл и в консоль перед вызовом `process_file`.
- `webapp.py` — минимальный веб-интерфейс на FastAPI: главная страница с формой
  загрузки `.xlsx`/`.xlsm`, обработка через `pipeline.process_file`, скачивание
  готового `report.xlsx` и `app.log`. Каждая загрузка — отдельное задание со своим
  ID (`uuid4().hex[:12]`) и подпапкой в `web_jobs/`, чтобы параллельные запросы не
  конфликтовали.
</architecture>

<code_style>
- Python 3.11+, type hints везде, dataclasses для структур данных.
- Комментарии короткие и по делу, на русском, без "простыней" — не нужно
  объяснять очевидные вещи или пересказывать код словами. Ориентируйся на стиль
  приложенных файлов.
- Логирование через стандартный `logging` (логгер `"orders_report"`), с уровнями
  INFO/WARNING/DEBUG для разных ситуаций.
- Без чрезмерно длинных докстрингов и без описания собственной архитектуры
  в комментариях внутри функций.
</code_style>

<deliverables>
1. Полный код недостающих файлов: `report.py`, `io_excel.py`, `notifier.py`,
   `pipeline.py`, `main.py`, `webapp.py`. Приложенные файлы (`constants.py`,
   `normalizers.py`, `validators.py`, `dedup.py`) выводить не нужно — они уже есть.
2. `requirements.txt` (openpyxl, fastapi, uvicorn, python-multipart, httpx,
   python-dotenv).
3. `.env.example` с переменными для Telegram-уведомлений.
4. `README.md`: короткое описание проекта, структура, установка, запуск CLI
   и веб-версии — только по существу продукта.
</deliverables>

<output_format>
Выведи каждый файл отдельным блоком с полным путем (например
`processor/report.py`) и содержимым, готовым к сохранению на диск как есть.
</output_format>
