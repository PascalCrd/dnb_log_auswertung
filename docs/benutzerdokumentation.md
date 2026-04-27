# Benutzerdokumentation — DNB Log Auswertung

Willkommen bei der Benutzerdokumentation für die DNB Log Auswertung. Dieses Werkzeug wurde entwickelt, um Apache-Webserver-Logs der Deutschen Nationalbibliothek lokal zu analysieren und übersichtlich aufzubereiten.

## 1. EINFÜHRUNG

### Was macht die Anwendung und wozu dient sie?
Die Anwendung "dnb_log_auswertung" ist ein Analyse-Werkzeug, mit dem Sie Logdateien Ihrer Webserver einlesen und auswerten können. Sie hilft dabei, den Datenverkehr (Traffic) besser zu verstehen, indem sie Anfragen automatisch bestimmten Diensten (z. B. dem Portal oder SRU-Schnittstellen) zuordnet und die Anfragenden in Gruppen wie "Mensch", "Bot" oder "KI-Crawler" einteilt.

### Für wen ist sie gedacht?
Diese Anwendung richtet sich an Mitarbeiter der DNB, die Statistiken über die Nutzung der Webdienste erstellen, Lastspitzen identifizieren oder den Einfluss von KI-Bots auf die Infrastruktur untersuchen möchten.

### Was wird benötigt um sie zu starten?
*   Eine aktuelle Version der Anwendung (als EXE oder Python-Paket).
*   Zugriff auf die Logdateien (lokal auf Ihrem Rechner/Netzlaufwerk oder Zugriff auf das Remote-Logarchiv).
*   Ein moderner Webbrowser für die grafische Oberfläche.

---

## 2. ANWENDUNG STARTEN

Es gibt zwei Wege, die Anwendung zu nutzen:

### a) Über die EXE / das CLI-Menü
Starten Sie die Datei `dnb_analytics.exe` (oder `main.py` über die Konsole). Es öffnet sich ein Text-Menü (Kommandozeile). Hier können Sie über die Zifferntasten `1` bis `6` verschiedene Funktionen direkt aufrufen.

### b) Direktstart der Weboberfläche
Wählen Sie im CLI-Menü den Punkt **1) Weboberflaeche starten**. 
*   Die Anwendung startet daraufhin einen lokalen Webserver.
*   Ihr Standardbrowser öffnet sich automatisch.
*   Sollte sich der Browser nicht öffnen, erreichen Sie die Oberfläche unter der Adresse: `http://127.0.0.1:8000`

**Empfohlener Browser:** Wir empfehlen die Nutzung eines aktuellen Browsers wie **Microsoft Edge**, **Google Chrome** oder **Mozilla Firefox**.

---

## 3. WEBOBERFLÄCHE — ÜBERSICHT

Die Weboberfläche ist in verschiedene Reiter unterteilt:

*   **Übersicht:** Zeigt die wichtigsten Kennzahlen und ein Ranking der Dienste mit dem höchsten Traffic.
*   **Lastspitzen:** Fokusiert auf Zeiten mit besonders hoher Auslastung und zeigt, wann die meisten Anfragen pro Sekunde (Peak RPS) auftraten.
*   **Durchschnitt:** Berechnet den durchschnittlichen Traffic pro Minute für die gewählten Dienste.
*   **Anfragende:** Schlüsselt auf, wer Ihre Dienste nutzt (Menschen, Suchmaschinen-Bots oder KI-Crawler).
*   **Statuscodes:** Zeigt die Verteilung der Server-Antworten (z. B. 200 für Erfolg, 404 für nicht gefunden).
*   **Importe:** Hier sehen Sie eine Liste aller bereits eingelesenen Log-Dateien und können Daten bei Bedarf wieder löschen.

### Filter und ihre Wirkung
Oben auf der Seite finden Sie die Filterleiste:
*   **Zeitraum (Von/Bis):** Schränkt die Analyse auf bestimmte Tage ein.
*   **Dienst:** Filtert die gesamte Ansicht auf einen speziellen Dienst.
*   **Anfrager-Gruppe:** Filtert nach bestimmten Gruppen (z. B. nur "Googlebot").
*   **IP-Adresse:** Sucht nach Zugriffen einer spezifischen IP.
*   **Gruppierung:** Ändert die Anzeige in den Tabellen (z. B. pro Tag, Woche oder Monat).

### Der Dienst-Suchfilter
Im Auswahlfeld "Dienst" können Sie entweder einen Dienst aus der Liste wählen oder den Namen direkt eintippen, um die Liste zu filtern. Die Liste ist unterteilt in "Häufige Dienste" und "Weitere Dienste".

---

## 4. LOGS IMPORTIEREN

Damit Daten angezeigt werden können, müssen Logdateien importiert werden.

### a) Lokaler Import (Datei oder Ordner)
1.  Wählen Sie im CLI-Menü Punkt **2) Logdateien oder Ordner einlesen**.
2.  Geben Sie den Pfad zur Datei oder zum gesamten Ordner ein (z. B. `C:\Logs\Januar`).
3.  Geben Sie den Zeitraum an, für den die Dateien eingelesen werden sollen (Format: JJJJMMDD).
4.  Die Anwendung scannt die Dateien und importiert nur neue, bisher unbekannte Einträge.

### b) Import aus dem Logarchiv (Remote)
1.  Wählen Sie im Menü Punkt **5) Aus Logarchiv importieren** oder nutzen Sie den Button **Log-Archiv (Remote)** in der Weboberfläche.
2.  Geben Sie die URL des Archivs sowie Ihren Benutzernamen und Ihr Passwort ein.
3.  Wählen Sie den gewünschten Zeitraum oder einzelne Dateien aus der Liste aus.

**Bedeutung der Farben und Status:**
*   **Grau / [Bereits importiert]:** Diese Datei wurde bereits eingelesen und wird beim erneuten Import übersprungen, um Dubletten zu vermeiden.

### Unterstützte Formate und Besonderheiten
*   Es werden Klartext-Logs (`.log`), Gzip-komprimierte Dateien (`.gz`) und Bzip2-Dateien (`.bz2`) unterstützt.
*   **Dekomprimierung:** Komprimierte Dateien werden automatisch während des Lesens entpackt.
*   **Dublettenprüfung:** Wenn eine Datei bereits importiert wurde (gleicher Name und gleiche Größe), wird sie ignoriert.

---

## 5. AUSWERTUNGEN VERSTEHEN

### Übersicht (Diagramme)
*   **Balkendiagramm:** Zeigt die Verteilung der Anfragen über die Zeit (z. B. pro Tag).
*   **Donut-Diagramm:** Veranschaulicht die Anteile der verschiedenen Dienste oder Anfragergruppen am Gesamtaufkommen.

### Lastspitzen und Peak RPS
Der **Peak RPS** (Requests Per Second) gibt an, wie viele Anfragen in der Spitze innerhalb einer einzigen Sekunde eines Zeitraums gemessen wurden. Dies ist relevant, um die maximale Belastung der Server zu bewerten, die über einfache Durchschnittswerte hinausgeht.

### Durchschnitt pro Minute
Dieser Wert gibt an, wie viele Anfragen im Schnitt pro Minute eingegangen sind, bezogen auf die Stunden, in denen der Dienst tatsächlich aktiv war. Er hilft dabei, das "Grundrauschen" eines Dienstes zu bewerten.

### Heatmap
Die Heatmap im Reiter "Lastspitzen" zeigt die Intensität der Zugriffe nach Wochentag (Y-Achse) und Uhrzeit (X-Achse). Dunklere Farben stehen für höheres Aufkommen. So lassen sich wiederkehrende Muster (z. B. nächtliche Backups oder morgendliche Nutzungshochs) schnell erkennen.

---

## 6. BERICHTE UND EXPORT

### CSV-Export
In fast allen Tabellen der Weboberfläche finden Sie einen Button **CSV exportieren**. Damit wird die aktuell angezeigte Tabelle als CSV-Datei heruntergeladen, die Sie in Excel weiterverarbeiten können. Als Trennzeichen wird das Semikolon (`;`) verwendet.

### PDF-Export
Über den Reiter "Übersicht" oder das CLI-Menü (Punkt 4) können Sie einen umfassenden PDF-Bericht erstellen. Dieser enthält:
*   Zusammenfassungen der wichtigsten Kennzahlen.
*   Grafiken (Balken- und Kuchendiagramme).
*   Tabellen der Top-Dienste und Lastspitzen.

### Speicherorte
*   **Manuelle Berichte aus dem CLI:** Diese werden standardmäßig im Ordner `berichte/` im Anwendungsverzeichnis gespeichert.
*   **PDF-Exporte:** Diese werden direkt im Hauptordner der Anwendung abgelegt (Dateiname: `dnb_bericht_DATUM_UHRZEIT.pdf`).

---

## 7. CLI-MENÜ

Das Textmenü bietet folgende Möglichkeiten:
1.  **Weboberflaeche starten:** Aktiviert die grafische Ansicht im Browser.
2.  **Logdateien oder Ordner einlesen:** Importiert lokale Dateien in die Datenbank.
3.  **Berichte erzeugen:** Erstellt standardisierte CSV- und Text-Statistiken im Ordner `berichte/`.
4.  **PDF exportieren:** Erzeugt den grafischen PDF-Gesamtbericht.
5.  **Aus Logarchiv importieren:** Ermöglicht den Fern-Import vom DMZ-Server.
6.  **Anwendung beenden:** Schließt das Programm und stoppt den Webserver.

**Wann nutzt man das CLI?**
Nutzen Sie das CLI vor allem für den ersten Import großer Datenmengen oder wenn Sie schnell standardisierte Berichte für Excel benötigen, ohne die Weboberfläche zu öffnen.

---

## 8. HÄUFIGE FRAGEN

**Warum werden manche Tage rot im Kalender angezeigt?**
*Dies ist ein Indikator dafür, dass für diesen Tag bereits Daten in der Datenbank vorhanden sind oder der Import für diesen Tag Fehler aufwies (z. B. unvollständige Dateien).*

**Was ist der Unterschied zwischen Bots und KI?**
*Suchmaschinen-Bots (wie der Googlebot) indexieren Seiten für die Suche. KI-Crawler (wie der GPTBot) sammeln Daten speziell für das Training von KI-Modellen. Die Anwendung unterscheidet diese Gruppen, damit Sie den Einfluss von KI-Training separat bewerten können.*

**Kann ich mehrere Dateien gleichzeitig importieren?**
*Ja. Wenn Sie im CLI einen Ordnerpfad angeben, scannt die Anwendung alle enthaltenen Logdateien und importiert sie in einem Rutsch.*

**Wie werden interne Zugriffe erkannt?**
*Anfragen von IP-Adressen, die zum internen Netzwerk der DNB gehören (private IP-Bereiche), werden automatisch als "Intern" markiert und können in den Filtern ein- oder ausgeschlossen werden.*

**Werden beim Löschen von Importen auch die Logdateien gelöscht?**
*Nein. Die Funktion "Löschen" im Reiter "Importe" entfernt lediglich die aggregierten Daten aus der Datenbank der Anwendung. Ihre originalen Logdateien auf der Festplatte oder im Archiv bleiben unberührt.*

---

## 9. FEHLERMELDUNGEN

*   **"Datenbank gesperrt (Database is locked)":**
    *   *Ursache:* Ein anderer Prozess (z. B. ein laufender Import) greift gerade schreibend auf die Datenbank zu.
    *   *Lösung:* Warten Sie kurz, bis der Import abgeschlossen ist, und versuchen Sie es erneut.
*   **"Verbindung fehlgeschlagen (Remote archive)":**
    *   *Ursache:* Falsche Zugangsdaten oder keine Netzwerkverbindung zum DMZ-Server.
    *   *Lösung:* Prüfen Sie Benutzernamen/Passwort und stellen Sie sicher, dass Sie Zugriff auf das interne Netz/VPN haben.
*   **"Dateiformat nicht unterstützt":**
    *   *Ursache:* Die Datei hat eine unbekannte Endung.
    *   *Lösung:* Stellen Sie sicher, dass die Dateien auf `.log`, `.gz` oder `.bz2` enden.
*   **"Keine Daten für diesen Zeitraum gefunden":**
    *   *Ursache:* Entweder wurden für diese Tage noch keine Logs importiert oder die Filter sind zu restriktiv eingestellt.
    *   *Lösung:* Prüfen Sie unter dem Reiter "Importe", welche Tage bereits eingelesen wurden, und passen Sie die Filter an.
