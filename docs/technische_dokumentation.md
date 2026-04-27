# Technische Dokumentation — DNB Log Auswertung

Diese Dokumentation beschreibt die Architektur, Funktionsweise und Wartung des Analyse-Werkzeugs für Apache-Webserver-Logs der Deutschen Nationalbibliothek (DNB).

## 1. PROJEKTÜBERSICHT

### Zweck der Anwendung
Die Anwendung dient der lokalen Analyse von Apache-Zugriffslogs. Sie ermöglicht es, große Mengen an Logdaten effizient einzulesen, zu kategorisieren (Dienste, Bots, KI-Crawler, interne Zugriffe) und grafisch sowie tabellarisch auszuwerten.

### Technologie-Stack
- **Programmiersprache:** Python 3.14+
- **Web-Framework:** FastAPI
- **Datenbank:** SQLite (für Aggregationen und Metadaten)
- **Templating:** Jinja2
- **PDF-Export:** ReportLab & Matplotlib
- **HTTP-Client:** Requests (für Remote-Importe)
- **Frontend:** HTML5, Vanilla JavaScript, Chart.js (via CDN)

### Systemvoraussetzungen
- Installiertes Python 3.14 oder neuer.
- Internetverbindung (nur für Chart.js CDN und Remote-Import aus dem DMZ-Logarchiv).
- Ausreichend Speicherplatz für die SQLite-Datenbank (wächst mit der Anzahl der Logs).

## 2. ARCHITEKTUR

Das Projekt folgt den Prinzipien des **Domain-Driven Design (DDD)** und ist in vier Schichten unterteilt.

### DDD-Schichtenmodell

1.  **Domain Layer (`app/domain/`):** Enthält die Geschäftslogik, Entitäten und Klassifizierungsregeln. Diese Schicht ist unabhängig von externen Bibliotheken (außer Standard-Python).
2.  **Infrastructure Layer (`app/infrastructure/`):** Implementiert den Datenzugriff (SQLite), das Parsing der Logdateien und den technischen PDF-Export.
3.  **Application Layer (`app/application/`):** Orchestriert die Domänenlogik und Infrastruktur, um Anwendungsfälle wie "Logs importieren" oder "Berichte erstellen" umzusetzen.
4.  **Interfaces Layer (`app/interfaces/`):** Enthält die Einstiegspunkte für den Benutzer (Weboberfläche via FastAPI und Kommandozeile).

### Abhängigkeitsregeln
Abhängigkeiten verlaufen strikt von außen nach innen:
`Interfaces -> Application -> Domain <- Infrastructure`.
Die Infrastruktur implementiert Details, die von der Application-Schicht genutzt werden.

### Architektur-Diagramm (ASCII)
```
      [ Interfaces ]
     (web.py, cli.py)
            |
      [ Application ]
 (import_service, report_service)
      /     |      \
     /      |    [ Infrastructure ]
    /       |   (repo, parser, pdf)
   /        |        /
  [      Domain      ]
(entities, catalog, utils)
```

## 3. DOMÄNEN-SCHICHT (domain/)

### entities.py
Die zentrale Klasse ist `LogEntry`. Sie repräsentiert eine einzelne Zeile aus einem Logfile nach dem Parsing.
- **`LogEntry`**: Übernimmt beim Instanziieren automatisch die Identifizierung des Dienstes, die Klassifizierung des Requesters (Mensch/Bot/KI) und prüft, ob es sich um eine interne IP handelt.
- **Attribute**: `vhost`, `ip`, `ts`, `method`, `path`, `status`, `bytes_`, `user_agent`, `service_name`, `category`, `requester_group`, `is_ki`, `internal`, `relevant`.

### service_catalog.py
Definiert, welche Webdienste die DNB trackt.
- **`ServiceDefinition`**: Dataklasse für Dienste (Key, Name, Kategorie, Host-Pattern, Pfad-Pattern).
- **`REQUIRED_SERVICES`**: Liste der Pflichtdienste (z. B. d-nb.info, portal.dnb.de, services.dnb.de/sru).
- **`identify_service(vhost, path)`**: Logik zur Zuordnung eines Logs zu einem Dienst basierend auf VHost und URL-Pfad.

### ip_utils.py & requester_classification.py
- **`is_internal_ip(ip)`**: Prüft mittels `ipaddress`, ob eine IP zum privaten oder reservierten Bereich gehört.
- **`identify_requester(user_agent)`**: Nutzt Regex-Patterns (`REQUESTER_PATTERNS`), um User-Agents bekannten Bots (Googlebot, Bingbot etc.) oder KI-Crawlern (GPTBot, ClaudeBot etc.) zuzuordnen.

## 4. INFRASTRUKTUR-SCHICHT (infrastructure/)

### repository.py
Das `AnalyticsRepository` kapselt alle SQL-Zugriffe auf die SQLite-Datenbank.

| Methode | Parameter | Rückgabe | Beschreibung |
| :--- | :--- | :--- | :--- |
| `is_file_processed` | `filename`, `filesize` | `bool` | Prüft, ob Datei bereits importiert wurde. |
| `save_import_batch` | `filename`, `entries`, ... | `None` | Aggregiert Log-Einträge und speichert sie. |
| `query_service_ranking` | `filters` | `list[dict]` | Liefert Traffic-Daten pro Dienst/Zeitraum. |
| `query_load_peaks` | `filters` | `list[dict]` | Findet stündliche Lastspitzen (Peak RPS). |
| `query_avg_per_minute` | `filters` | `list[dict]` | Berechnet Ø-Anfragen pro Minute. |
| `query_chart_data` | `filters` | `list[dict]` | Daten für die Zeitverlauf-Charts. |
| `delete_by_date` | `source_date` | `None` | Löscht alle Daten eines Import-Tags. |

### parser.py
Verantwortlich für das Lesen von Dateien.
- **Format:** Erwartet das "Combined Log Format", erweitert um `LOCAL_IP` und `DURATION` am Ende der Zeile.
- **Logik:** Unterstützt Klartext, `.gz` (Gzip) und `.bz2` (Bzip2). Nutzt reguläre Ausdrücke für maximale Robustheit.

### pdf_export.py
Nutzt `reportlab` zur PDF-Erzeugung und `matplotlib` für die Diagramme.
- Erstellt ein Deckblatt mit Metadaten.
- Rendert Tabellen für Übersicht, Lastspitzen und Anfrager.
- Generiert PNG-Grafiken on-the-fly und bettet sie ins PDF ein.

### settings.py
Zentrale Konfiguration:
- `DB_NAME`: Name der SQLite-Datei (`dnb_analytics.db`).
- `DEFAULT_REPORT_DIR`: Zielordner für CSV/TXT Exports.
- `DEFAULT_REMOTE_URL`: Standard-URL für das DMZ-Logarchiv.

## 5. ANWENDUNGS-SCHICHT (application/)

### import_service.py
Beschreibt den Ablauf des Datenimports:
1.  **Dateiensuche:** Scannt Ordner nach passenden Mustern (`*.log`, `*.gz`, `*.bz2`).
2.  **Filterung:** Prüft den Dateinamen auf ein Datum (JJJJMMDD) und gleicht es mit dem gewünschten Zeitraum ab.
3.  **Dublettenprüfung:** Fragt das Repository, ob die Datei bereits verarbeitet wurde.
4.  **Parsing & Klassifizierung:** Liest die Datei zeilenweise, erstellt `LogEntry`-Objekte.
5.  **Persistenz:** Übergibt die Objekte im Batch an das Repository zur Aggregation.

### report_service.py
Stellt Funktionen zur Verfügung, um standardisierte Auswertungen zu triggern (CSV, TXT, PDF).

## 6. SCHNITTSTELLEN-SCHICHT (interfaces/)

### web.py (FastAPI Endpunkte)

| Methode | Pfad | Parameter | Rückgabe |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | `filters` (Query) | HTML (Dashboard) |
| `GET` | `/api/charts` | `filters` | JSON (Chart-Daten) |
| `GET` | `/api/pdf_export` | `filters` | File (PDF-Download) |
| `POST` | `/remote/list` | `url`, `auth` | JSON (Dateiliste Archiv) |
| `POST` | `/remote/import` | `filenames` | JSON (Status) |
| `POST` | `/imports/loeschen` | `source_date` | Redirect |

### cli.py
Bietet ein textbasiertes Menü:
1.  **Weboberfläche starten:** Startet `uvicorn` und öffnet `127.0.0.1:8000`.
2.  **Einlesen:** Importiert lokale Log-Dateien.
3.  **Berichte:** Erzeugt CSV/TXT-Dateien im Ordner `berichte/`.
4.  **PDF exportieren:** Erzeugt den PDF-Bericht via CLI.
5.  **Archiv-Import:** Interaktiver Import vom DMZ-Server.

## 7. DATENBANKSCHEMA

### Tabelle: `processed_files` (Import-Log)
| Spalte | Typ | Bedeutung |
| :--- | :--- | :--- |
| `filename` | TEXT | Name der Originaldatei |
| `filesize` | INTEGER | Größe zur Dublettenprüfung |
| `source_date` | TEXT | Datum der Logs (YYYY-MM-DD) |
| `processed_at` | TIMESTAMP | Zeit des Imports |

### Tabelle: `stats_hourly` (Haupt-Datenquelle)
| Spalte | Typ | Bedeutung |
| :--- | :--- | :--- |
| `ts_hour` | TEXT | Zeitstempel (Stunde) |
| `dienst` | TEXT | Name des Dienstes |
| `requester_group`| TEXT | Klassifizierung (z.B. Googlebot) |
| `req_total` | INTEGER | Summe aller Anfragen |
| `req_bot` | INTEGER | Davon Bots |
| `req_ki` | INTEGER | Davon KI |
| `max_rps` | INTEGER | Höchste gemessene Requests/Sekunde |

## 8. REMOTE-IMPORT

Der Import aus dem DMZ-Logarchiv erfolgt über HTTP Basic Auth.
1.  **Listing:** Die Anwendung parst das HTML-Directory-Listing des Apache-Servers (`ApacheDirectoryParser`).
2.  **Streaming:** Gewählte Dateien werden gestreamt geladen.
3.  **On-the-fly Dekomprimierung:** Die `.bz2`-Daten werden im Speicher entpackt und direkt verarbeitet, ohne sie permanent zwischenzuspeichern.
4.  **Sicherheit:** Zugangsdaten werden nur zur Laufzeit verwendet und nicht in der Datenbank gespeichert.

## 9. ERWEITERUNG UND WARTUNG

### Neuen Dienst hinzufügen
In `app/domain/service_catalog.py` eine neue `ServiceDefinition` zur Liste `REQUIRED_SERVICES` oder `ADDITIONAL_SERVICES` hinzufügen. Das System erkennt den Dienst beim nächsten Import automatisch.

### Neue Auswertung hinzufügen
1.  SQL-Query im `AnalyticsRepository` ergänzen.
2.  Neuen Endpunkt in `web.py` oder Menüpunkt in `cli.py` anlegen.
3.  Ggf. PDF-Sektion in `pdf_export.py` hinzufügen.

### Anwendung aktualisieren
Neue Code-Version einspielen und Abhängigkeiten via pip prüfen:
`pip install fastapi uvicorn reportlab matplotlib requests`
Die SQLite-Datenbank wird beim Start automatisch migriert, falls Spalten fehlen.
