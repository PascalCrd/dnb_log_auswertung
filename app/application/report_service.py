import csv
from pathlib import Path

from app.infrastructure.repository import AnalyticsRepository
from app.infrastructure.report_writer import render_text_table
from app.infrastructure.pdf_export import PDFExporter


def _write_csv(path: Path, rows: list[dict]):
    if not rows:
        path.write_text("", encoding="utf-8")
        return

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def _write_txt(path: Path, title: str, rows: list[dict]):
    path.write_text(render_text_table(title, rows), encoding="utf-8")


def create_standard_reports(repository: AnalyticsRepository, target_dir: str = "berichte") -> list[str]:
    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)

    created: list[str] = []

    service_day = repository.query_service_ranking({
        "grain": "day",
        "sort_by": "req_total",
        "sort_dir": "desc",
        "limit": 1000,
    })
    service_week = repository.query_service_ranking({
        "grain": "week",
        "sort_by": "req_total",
        "sort_dir": "desc",
        "limit": 1000,
    })
    service_month = repository.query_service_ranking({
        "grain": "month",
        "sort_by": "req_total",
        "sort_dir": "desc",
        "limit": 1000,
    })
    requester_month = repository.query_requester_summary({
        "grain": "month",
        "sort_by": "req_total",
        "sort_dir": "desc",
        "limit": 500,
    })
    status_month = repository.query_status_summary({
        "grain": "month",
        "sort_by": "req_total",
        "sort_dir": "desc",
        "limit": 500,
    })

    bundles = [
        ("dienst_ranking_tag", "Dienst-Ranking pro Tag", service_day),
        ("dienst_ranking_woche", "Dienst-Ranking pro Woche", service_week),
        ("dienst_ranking_monat", "Dienst-Ranking pro Monat", service_month),
        ("anfragergruppen_monat", "Anfragergruppen pro Monat", requester_month),
        ("statuscodes_monat", "Statuscodes pro Monat", status_month),
    ]

    for stem, title, rows in bundles:
        csv_path = target / f"{stem}.csv"
        txt_path = target / f"{stem}.txt"
        _write_csv(csv_path, rows)
        _write_txt(txt_path, title, rows)
        created.extend([str(csv_path), str(txt_path)])

    return created


def generate_pdf_report(repository: AnalyticsRepository, filters: dict, output_path: str | Path):
    exporter = PDFExporter(repository)
    return exporter.generate(filters, output_path)
