# Веб-интерфейс на FastAPI: загрузка исходного Excel-файла, формирование
# отчета по мастерам и скачивание результата (report.xlsx, app.log).
#
# Запуск:
#   uvicorn webapp:app --reload
#   затем открыть http://127.0.0.1:8000/
#
# Каждая загрузка обрабатывается как отдельное задание (job) со своим ID
# и своей подпапкой в web_jobs/ - так параллельные загрузки не перезаписывают
# файлы друг друга.
from __future__ import annotations

import html
import logging
import shutil
import uuid
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from processor.pipeline import process_file

BASE_DIR = Path(__file__).resolve().parent
JOBS_DIR = BASE_DIR / "web_jobs"
JOBS_DIR.mkdir(exist_ok=True)

LOG_FORMAT = logging.Formatter(
    "%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger("orders_report")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    # Общий лог сервиса - старты/остановки заданий, отдельно от
    # индивидуальных app.log каждого задания (см. _job_log_handler)
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(LOG_FORMAT)
    logger.addHandler(console)

app = FastAPI(title="Отчет по заказам мастеров")


PAGE_STYLE = """
<style>
  body { font-family: Arial, sans-serif; max-width: 720px; margin: 48px auto; padding: 0 16px; color: #1a1a2e; }
  h1 { font-size: 22px; }
  .card { border: 1px solid #ddd; border-radius: 10px; padding: 24px; margin-top: 20px; }
  .btn { display: inline-block; background: #305496; color: #fff; padding: 10px 18px;
         border-radius: 6px; text-decoration: none; border: none; font-size: 15px; cursor: pointer; }
  .btn:hover { background: #223a68; }
  table { border-collapse: collapse; width: 100%; margin-top: 12px; }
  td, th { padding: 6px 10px; text-align: left; border-bottom: 1px solid #eee; font-size: 14px; }
  .error { color: #C00000; font-weight: bold; }
  .muted { color: #666; font-size: 13px; }
  input[type=file] { margin: 12px 0; }
</style>
"""

INDEX_HTML = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<title>Отчет по заказам мастеров</title>{PAGE_STYLE}</head>
<body>
  <h1>Отчет по заказам мастеров</h1>
  <div class="card">
    <p>Загрузите исходный Excel-файл с листом «Заказы_сырье» — он будет
    провалидирован, нормализован, и вы сможете скачать готовый
    <code>report.xlsx</code> и лог обработки <code>app.log</code>.</p>
    <form action="/process" method="post" enctype="multipart/form-data">
      <input type="file" name="file" accept=".xlsx,.xlsm" required>
      <br>
      <button class="btn" type="submit">Загрузить и обработать</button>
    </form>
  </div>
</body></html>
"""


def _job_log_handler(log_path: Path) -> logging.FileHandler:
    handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(LOG_FORMAT)
    return handler


def _render_result(job_id: str, summary: dict | None, error: str | None) -> str:
    if error:
        body = f"""
        <div class="card">
          <p class="error">Не удалось обработать файл: {html.escape(error)}</p>
          <p><a href="/download/{job_id}/log">Скачать app.log</a></p>
          <p><a href="/">&larr; Загрузить другой файл</a></p>
        </div>
        """
    else:
        rows = "".join(
            f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
            for k, v in [
                ("Всего строк в файле", summary["total_rows"]),
                ("Валидных заказов", summary["valid_rows"]),
                ("Строк с ошибками", summary["error_rows"]),
                ("Доля ошибок", f"{summary['error_share_pct']}%"),
                ("Мастеров в отчете", summary["masters_count"]),
            ]
        )
        body = f"""
        <div class="card">
          <p>Обработка завершена успешно.</p>
          <table>{rows}</table>
          <p style="margin-top:18px;">
            <a class="btn" href="/download/{job_id}/report">Скачать report.xlsx</a>
            &nbsp;
            <a class="btn" href="/download/{job_id}/log" style="background:#555;">Скачать app.log</a>
          </p>
          <p class="muted">Если настроены переменные окружения
          TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID — уведомление уже отправлено
          в Telegram (см. app.log, если отправка не удалась).</p>
          <p><a href="/">&larr; Загрузить другой файл</a></p>
        </div>
        """
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<title>Результат обработки</title>{PAGE_STYLE}</head>
<body><h1>Результат обработки</h1>{body}</body></html>"""


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return INDEX_HTML


@app.post("/process", response_class=HTMLResponse)
async def process(file: UploadFile = File(...)) -> str:
    filename = Path(file.filename or "upload.xlsx").name  # защита от path-traversal
    if not filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="Ожидается файл Excel (.xlsx/.xlsm)")

    job_id = uuid.uuid4().hex[:12]
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    input_path = job_dir / filename
    with input_path.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    output_path = job_dir / "report.xlsx"
    log_path = job_dir / "app.log"

    handler = _job_log_handler(log_path)
    logger.addHandler(handler)
    summary = None
    error = None
    try:
        logger.info("=== [job %s] Запуск обработки заказов (веб) ===", job_id)
        summary = process_file(str(input_path), str(output_path), notify=True)
    except Exception as exc:  # намеренно широкий except: ошибка не должна валить сервис
        logger.exception("[job %s] Ошибка обработки файла", job_id)
        error = str(exc)
    finally:
        logger.removeHandler(handler)
        handler.close()

    return _render_result(job_id, summary, error)


@app.get("/download/{job_id}/report")
async def download_report(job_id: str) -> FileResponse:
    path = JOBS_DIR / job_id / "report.xlsx"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Отчет не найден")
    return FileResponse(
        path, filename="report.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.get("/download/{job_id}/log")
async def download_log(job_id: str) -> FileResponse:
    path = JOBS_DIR / job_id / "app.log"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Лог не найден")
    return FileResponse(path, filename="app.log", media_type="text/plain")
