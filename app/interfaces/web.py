import sys
import os
from pathlib import Path

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.domain.service_catalog import get_required_service_names
from app.infrastructure.repository import AnalyticsRepository
from app.infrastructure.settings import DB_NAME, DEFAULT_REMOTE_URL
from app.application.import_service import fetch_remote_file_list, import_remote_logs
from app.application.report_service import generate_pdf_report

app = FastAPI(title="DNB Log Auswertung", debug=True)

def get_resource_path(relative_path: str) -> Path:
    """Liefert den absoluten Pfad zur Ressource, passend für Entwicklung und PyInstaller Onefile."""
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller Onefile legt Ressourcen in einem temporären Ordner ab
        return Path(sys._MEIPASS) / relative_path
    
    # In der Entwicklung liegt alles relativ zum Root
    return Path(__file__).resolve().parent.parent.parent / relative_path

def get_exe_dir() -> Path:
    """Liefert das Verzeichnis, in dem die EXE (oder das Skript) liegt."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(os.getcwd())

STATIC_DIR = get_resource_path("static")
TEMPLATES_DIR = get_resource_path("templates")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

INDEX_TEMPLATE = TEMPLATES_DIR / "index.html"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
repository = AnalyticsRepository(DB_NAME)


def format_number(value):
    try:
        if value is None:
            return "0"
        return f"{value:,}".replace(",", ".")
    except (ValueError, TypeError):
        return value


templates.env.filters["format_number"] = format_number


def _merge_service_options() -> list[str]:
    mandatory = get_required_service_names()
    db_services = repository.list_services()

    other = []
    seen = set(mandatory)

    for value in db_services:
        if not value or value in seen:
            continue
        seen.add(value)
        other.append(value)

    other.sort()

    # We return a list with a special separator marker
    return mandatory + ["---"] + other


@app.get("/health", response_class=HTMLResponse)
def health():
    return HTMLResponse("<h1>OK</h1>")


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    if not TEMPLATES_DIR.exists():
        return HTMLResponse(
            f"<h1>Fehler</h1><p>Template-Ordner nicht gefunden: {TEMPLATES_DIR}</p>",
            status_code=500,
        )

    if not INDEX_TEMPLATE.exists():
        return HTMLResponse(
            f"<h1>Fehler</h1><p>Template-Datei nicht gefunden: {INDEX_TEMPLATE}</p>",
            status_code=500,
        )

    filters = {
        "date_from": request.query_params.get("date_from", ""),
        "date_to": request.query_params.get("date_to", ""),
        "dienst": request.query_params.get("dienst", ""),
        "ua_group": request.query_params.get("ua_group", ""),
        "ip": request.query_params.get("ip", ""),
        "grain": request.query_params.get("grain", "day"),
        "sort_by": request.query_params.get("sort_by", "req_total"),
        "sort_dir": request.query_params.get("sort_dir", "desc"),
        "limit": request.query_params.get("limit", "200"),
    }

    try:
        service_rows = repository.query_service_ranking(filters)
        requester_rows = repository.query_requester_summary(filters)
        status_rows = repository.query_status_summary(filters)
        import_rows = repository.list_processed_files()
        oldest_date = repository.get_oldest_source_date()
        load_peaks = repository.query_load_peaks(filters)
        avg_per_minute = repository.query_avg_per_minute(filters)
        services = _merge_service_options()
    except Exception as exc:
        return HTMLResponse(
            f"<h1>Datenfehler</h1><pre>{type(exc).__name__}: {exc}</pre>",
            status_code=500,
        )

    context = {
        "request": request,
        "service_rows": service_rows,
        "requester_rows": requester_rows,
        "status_rows": status_rows,
        "import_rows": import_rows,
        "oldest_date": oldest_date,
        "load_peaks": load_peaks,
        "avg_per_minute": avg_per_minute,
        "services": services,
        "filters": filters,
        "default_remote_url": DEFAULT_REMOTE_URL,
    }

    try:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context=context,
        )
    except Exception as exc:
        return HTMLResponse(
            f"<h1>Template-Fehler</h1><pre>{type(exc).__name__}: {exc}</pre>",
            status_code=500,
        )


@app.get("/api/charts")
def api_charts(request: Request):
    filters = {
        "date_from": request.query_params.get("date_from", ""),
        "date_to": request.query_params.get("date_to", ""),
        "dienst": request.query_params.get("dienst", ""),
        "ua_group": request.query_params.get("ua_group", ""),
        "ip": request.query_params.get("ip", ""),
        "grain": request.query_params.get("grain", "day"),
    }
    
    try:
        overview_series = repository.query_chart_data(filters)
        peaks_series = repository.query_peaks_series(filters)
        heatmap_data = repository.query_heatmap_data(filters)
        
        return {
            "overview_series": overview_series,
            "peaks_series": peaks_series,
            "heatmap_data": heatmap_data,
        }
    except Exception as exc:
        return {"error": str(exc)}


@app.get("/api/pdf_export")
async def api_pdf_export(request: Request):
    filters = {
        "date_from": request.query_params.get("date_from", ""),
        "date_to": request.query_params.get("date_to", ""),
        "dienst": request.query_params.get("dienst", ""),
        "ua_group": request.query_params.get("ua_group", ""),
        "ip": request.query_params.get("ip", ""),
    }
    
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"dnb_bericht_{timestamp}.pdf"
    
    # We use a temporary file or a dedicated directory
    tmp_dir = Path("berichte")
    tmp_dir.mkdir(exist_ok=True)
    output_path = tmp_dir / filename
    
    try:
        generate_pdf_report(repository, filters, output_path)
        return FileResponse(
            path=output_path,
            filename=filename,
            media_type="application/pdf"
        )
    except Exception as exc:
        return HTMLResponse(f"<h1>Export-Fehler</h1><pre>{exc}</pre>", status_code=500)


@app.post("/remote/list")
async def remote_list(url: str = Form(...), username: str = Form(...), password: str = Form(...)):
    try:
        files = fetch_remote_file_list(url, username, password, repository)
        return {"success": True, "files": files}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


@app.post("/remote/import")
async def remote_import(
    url: str = Form(...), 
    username: str = Form(...), 
    password: str = Form(...),
    filenames: str = Form(...) # comma-separated
):
    try:
        all_files = fetch_remote_file_list(url, username, password, repository)
        selected_names = set(filenames.split(","))
        selected_files = [f for f in all_files if f["name"] in selected_names]
        
        if not selected_files:
            return {"success": False, "error": "Keine Dateien ausgewählt."}
            
        imported_files, imported_entries = import_remote_logs(
            selected_files, url, username, password, repository
        )
        
        return {
            "success": True, 
            "imported_files": imported_files, 
            "imported_entries": imported_entries
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


@app.post("/imports/loeschen")
async def delete_import(request: Request, source_date: str = Form(...)):
    repository.delete_by_date(source_date)
    return RedirectResponse(url="/?msg=geloescht", status_code=303)
