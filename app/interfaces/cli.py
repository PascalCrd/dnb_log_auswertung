import re
import getpass
from pathlib import Path

from app.application.import_service import import_logs, fetch_remote_file_list, import_remote_logs
from app.application.report_service import create_standard_reports
from app.infrastructure.repository import AnalyticsRepository
from app.infrastructure.settings import DB_NAME, DEFAULT_REPORT_DIR


_DATE_INPUT_RE = re.compile(r"^\d{8}$")


def _read_required_date(prompt: str) -> str:
    while True:
        value = input(prompt).strip()
        if not _DATE_INPUT_RE.match(value):
            print("Bitte Datum im Format JJJJMMDD eingeben, z. B. 20250115.")
            continue
        return value


def _start_web_app():
    try:
        import uvicorn
    except ImportError:
        print("Uvicorn ist nicht installiert.")
        print("Installation: python -m pip install uvicorn fastapi jinja2")
        return

    print("\nWebanwendung wird gestartet ...")
    print("Aufruf im Browser: http://127.0.0.1:8000")
    print("Beenden mit STRG+C\n")

    uvicorn.run(
        "app.interfaces.web:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )


def _write_test_log_line():
    target_dir = Path("test_logs")
    target_dir.mkdir(exist_ok=True)

    file_path = target_dir / "access_test_20250115.log"

    line = (
        'services.dnb.de 203.0.113.10 - - '
        '[15/Jan/2025:10:15:42 +0100] '
        '"GET /sru HTTP/1.1" 200 1234 "-" '
        '"Mozilla/5.0 (compatible; TestClient/1.0)" '
        'LOCAL_IP=10.0.0.5 DURATION=15'
    )

    file_path.write_text(line + "\n", encoding="utf-8")
    print(f"\nTest-Log geschrieben: {file_path}")
    print("Enthaelt eine Anfrage auf services.dnb.de/sru")
    return file_path


def run_cli():
    repository = AnalyticsRepository(DB_NAME)

    while True:
        print("\n" + "=" * 50)
        print("      DNB LOG-AUSWERTUNG")
        print("=" * 50)
        print("  1) Log-Datei(en) oder Ordner einlesen")
        print("  2) Standardberichte erzeugen")
        print("  3) Webanwendung starten")
        print("  4) Test-Log fuer SRU erzeugen")
        print("  5) Aus Logarchiv importieren")
        print("  6) Beenden")

        choice = input("\nDeine Wahl: ").strip()

        if choice == "1":
            path_str = input("Pfad zur Log-Datei oder zum Ordner: ").strip().strip('"').strip("'")
            start_date = _read_required_date("Startdatum (JJJJMMDD): ")
            end_date = _read_required_date("Enddatum   (JJJJMMDD): ")

            try:
                imported_files, imported_entries = import_logs(
                    path_str=path_str,
                    repository=repository,
                    start_date=start_date,
                    end_date=end_date,
                )
                print(f"\nFertig. {imported_files} neue Datei(en) eingelesen.")
                print(f"Insgesamt {imported_entries:,} Eintraege verarbeitet.")
            except (FileNotFoundError, ValueError) as exc:
                print(f"Fehler: {exc}")

        elif choice == "2":
            created = create_standard_reports(repository, DEFAULT_REPORT_DIR)
            print("\nBerichte erzeugt:")
            for path in created:
                print(f" - {path}")

        elif choice == "3":
            _start_web_app()

        elif choice == "4":
            _write_test_log_line()

        elif choice == "5":
            url = input("URL zum Logarchiv: ").strip()
            username = input("Benutzername: ").strip()
            password = getpass.getpass("Passwort: ")

            try:
                print("\nVerbindung wird hergestellt ...")
                files = fetch_remote_file_list(url, username, password, repository)
                
                if not files:
                    print("Keine Dateien gefunden.")
                    continue

                print("\nGefundene Dateien:")
                for i, f in enumerate(files, 1):
                    status = "[Bereits importiert]" if f["processed"] else ""
                    print(f" {i:2}) {f['name']} ({f['size']}) {status}")

                selection = input("\nAuswahl (z.B. 'alle', '1,3,5', '1-10', '20250101-20250131' oder Enter zum Abbrechen): ").strip().lower()
                if not selection:
                    continue

                selected_files = []
                if selection == "alle":
                    selected_files = [f for f in files if not f["processed"]]
                elif "-" in selection and len(selection) == 17 and selection.replace("-", "").isdigit():
                    # Date range YYYYMMDD-YYYYMMDD
                    start_d, end_d = selection.split("-")
                    in_range = []
                    new_files = []
                    already_imported = 0
                    
                    for f in files:
                        match = re.search(r"\.(\d{8})\.", f["name"])
                        if match:
                            file_date = match.group(1)
                            if start_d <= file_date <= end_d:
                                in_range.append(f)
                                if f["processed"]:
                                    already_imported += 1
                                else:
                                    new_files.append(f)
                    
                    if not in_range:
                        print(f"Keine Dateien im Zeitraum {start_d} bis {end_d} gefunden.")
                        continue
                        
                    print(f"\n{len(in_range)} Dateien im Zeitraum gefunden ({len(new_files)} neu, {already_imported} bereits importiert).")
                    confirm = input("Jetzt importieren? [J/n]: ").strip().lower()
                    if confirm and confirm != "j":
                        continue
                    selected_files = new_files
                elif "," in selection or "-" in selection or selection.isdigit():
                    indices = set()
                    for part in selection.split(","):
                        if "-" in part:
                            start, end = part.split("-")
                            for idx in range(int(start), int(end) + 1):
                                indices.add(idx)
                        else:
                            indices.add(int(part))
                    
                    for idx in sorted(indices):
                        if 1 <= idx <= len(files):
                            selected_files.append(files[idx-1])
                
                if not selected_files:
                    print("Keine Dateien ausgewählt.")
                    continue

                print(f"\nImportiere {len(selected_files)} Datei(en) ...")
                
                def progress(filename, current, total):
                    print(f" [{current}/{total}] Verarbeite: {filename} ...", end="", flush=True)

                imported_files, imported_entries = import_remote_logs(
                    selected_files, url, username, password, repository,
                    progress_callback=progress
                )
                # Note: progress_callback in import_remote_logs doesn't print "OK", 
                # I should probably adjust it to match the local import output style.
                print(f"\nFertig. {imported_files} Datei(en) erfolgreich importiert.")
                print(f"Insgesamt {imported_entries:,} Eintraege verarbeitet.")

            except Exception as exc:
                print(f"Fehler: {exc}")

        elif choice == "6":
            print("Programm beendet.")
            break

        else:
            print("Ungueltige Wahl.")