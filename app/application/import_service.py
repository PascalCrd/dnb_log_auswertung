import re
from datetime import datetime
from pathlib import Path

from app.infrastructure.parser import read_log_file, read_log_stream
from app.infrastructure.remote_storage import list_remote_files, download_file_stream


DATE_RE = re.compile(r"(\d{8})")


def _parse_apache_size(size_str: str) -> int:
    if not size_str or size_str == "---":
        return 0

    match = re.match(r"(\d+\.?\d*)([KMG]?)", size_str)
    if not match:
        return 0

    val = float(match.group(1))
    unit = match.group(2)

    if unit == "K": val *= 1024
    elif unit == "M": val *= 1024 * 1024
    elif unit == "G": val *= 1024 * 1024 * 1024

    return int(val)


def _extract_log_variant(filename: str) -> str | None:
    # Sucht nach dem Servernamen-Teil, z.B. .prodchi0. oder .prodwap0.
    match = re.search(r"\.prod([A-Za-z0-9]+)\.", filename)
    return match.group(1).lower() if match else None


def _extract_source_date_raw(filename: str) -> str | None:
    match = DATE_RE.search(filename)
    return match.group(1) if match else None


def _format_yyyymmdd(value: str) -> str:
    return f"{value[:4]}-{value[4:6]}-{value[6:]}"


def _collect_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]

    files: list[Path] = []
    for pattern in ("*.log", "*.gz", "*.bz2", "*.prod*"):
        files.extend(path.rglob(pattern))

    return sorted(set(files))


def _is_in_range(date_value: str, start_date: str, end_date: str) -> bool:
    return start_date <= date_value <= end_date


def import_logs(
    path_str: str,
    repository: AnalyticsRepository,
    start_date: str,
    end_date: str,
) -> tuple[int, int]:
    base_path = Path(path_str)

    if not base_path.exists():
        raise FileNotFoundError(f"Pfad nicht gefunden: {base_path}")

    if start_date > end_date:
        raise ValueError("Startdatum darf nicht groesser als Enddatum sein.")

    all_files = _collect_files(base_path)
    if not all_files:
        return 0, 0

    selected_files: list[Path] = []
    skipped_without_date = 0

    for file_path in all_files:
        raw_date = _extract_source_date_raw(file_path.name)
        if not raw_date:
            skipped_without_date += 1
            continue

        if _is_in_range(raw_date, start_date, end_date):
            selected_files.append(file_path)

    if not selected_files:
        print("\nKeine Dateien im gewuenschten Datumsbereich gefunden.")
        if skipped_without_date:
            print(f"Dateien ohne erkennbares Datum uebersprungen: {skipped_without_date}")
        return 0, 0

    imported_files = 0
    imported_entries = 0

    print(f"\nGefundene Dateien im Bereich {start_date} bis {end_date}: {len(selected_files)}")
    if skipped_without_date:
        print(f"Dateien ohne erkennbares Datum uebersprungen: {skipped_without_date}")

    for file_path in selected_files:
        source_date_raw = _extract_source_date_raw(file_path.name)
        if source_date_raw is None:
            continue

        file_size = file_path.stat().st_size
        if repository.is_file_processed(file_path.name, file_size):
            print(f" Uebersprungen (bereits verarbeitet): {file_path.name}")
            continue

        source_date = _format_yyyymmdd(source_date_raw)
        log_variant = _extract_log_variant(file_path.name)

        print(
            f" Verarbeite: {file_path.name} "
            f"(Log-Tag: {source_date}, Variante: {log_variant}) ...",
            end="",
            flush=True,
        )

        try:
            entries, errors = read_log_file(file_path)
            repository.save_import_batch(
                filename=file_path.name,
                filesize=file_size,
                entries=entries,
                source_date=source_date,
                log_variant=log_variant,
                parse_errors=errors,
                file_path=str(file_path)
            )
            imported_files += 1
            imported_entries += len(entries)
            print(f" OK ({len(entries):,} Eintraege, {errors:,} Parsing-Fehler)")
        except Exception as exc:
            print(f" FEHLER: {exc}")

    return imported_files, imported_entries


def fetch_remote_file_list(url, username, password, repository: AnalyticsRepository):
    remote_files = list_remote_files(url, username, password)
    result = []
    for f in remote_files:
        size_bytes = _parse_apache_size(f["size"])
        # WICHTIG: Hier rufen wir is_file_processed nur mit dem Namen auf (size=None),
        # da die Größe im HTML-Listing ungenau/gerundet ist.
        f["processed"] = repository.is_file_processed(f["name"])
        f["size_bytes"] = size_bytes
        result.append(f)
    return result


def import_remote_logs(
    selected_files: list[dict],
    url, username, password,
    repository: AnalyticsRepository,
    progress_callback=None
) -> tuple[int, int]:
    imported_files = 0
    imported_entries = 0

    for i, file_info in enumerate(selected_files):
        if progress_callback:
            progress_callback(file_info["name"], i + 1, len(selected_files))

        source_date_raw = _extract_source_date_raw(file_info["name"])
        if source_date_raw is None:
            continue

        source_date = _format_yyyymmdd(source_date_raw)
        log_variant = _extract_log_variant(file_info["name"])

        try:
            stream = download_file_stream(file_info["url"], username, password)
            entries, errors = read_log_stream(stream, file_info["name"])

            repository.save_import_batch(
                filename=file_info["name"],
                filesize=file_info["size_bytes"],
                entries=entries,
                source_date=source_date,
                log_variant=log_variant,
                parse_errors=errors,
                file_path=file_info["url"]
            )
            imported_files += 1
            imported_entries += len(entries)
        except Exception as exc:
            print(f" Fehler beim Import von {file_info['name']}: {exc}")

    return imported_files, imported_entries