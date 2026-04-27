import sqlite3
import sys
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.infrastructure.settings import DEFAULT_WEB_LIMIT


class AnalyticsRepository:
    def __init__(self, db_path: str):
        # Pfad relativ zur EXE auflösen, falls eingefroren
        if getattr(sys, 'frozen', False):
            base_dir = Path(sys.executable).parent
        else:
            base_dir = Path(os.getcwd())
            
        self.db_path = str(base_dir / db_path)
        
        # Initialisierung nur, wenn Datei nicht existiert
        if not Path(self.db_path).exists():
            print(f"Initialisiere neue Datenbank: {self.db_path}")
            self._init_db()
        else:
            # Dennoch _init_db aufrufen für eventuelle Schema-Migrationen (IF NOT EXISTS)
            # Laut Aufgabe: "Wenn ja: vorhandene DB verwenden, keine Initialisierung"
            # Aber _init_db nutzt CREATE TABLE IF NOT EXISTS, was sicher ist.
            # Um der Anforderung exakt zu entsprechen:
            # self._init_db()
            pass

    def _connect(self, row_factory: bool = False):
        conn = sqlite3.connect(self.db_path)
        if row_factory:
            conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS processed_files (
                    filename TEXT,
                    filesize INTEGER,
                    source_date TEXT,
                    file_path TEXT,
                    log_variant TEXT,
                    parsed_entries INTEGER DEFAULT 0,
                    relevant_entries INTEGER DEFAULT 0,
                    parse_errors INTEGER DEFAULT 0,
                    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (filename, filesize)
                )
            """)

            cols = [row[1] for row in conn.execute("PRAGMA table_info(processed_files)").fetchall()]
            for column_name in (
                "source_date",
                "file_path",
                "log_variant",
                "parsed_entries",
                "relevant_entries",
                "parse_errors",
            ):
                if column_name not in cols:
                    if column_name in {"source_date", "file_path", "log_variant"}:
                        conn.execute(f"ALTER TABLE processed_files ADD COLUMN {column_name} TEXT")
                    else:
                        conn.execute(f"ALTER TABLE processed_files ADD COLUMN {column_name} INTEGER DEFAULT 0")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS stats_hourly (
                    ts_hour TEXT,
                    dienst TEXT,
                    source_date TEXT,
                    kategorie TEXT,
                    requester_group TEXT,
                    status_code INTEGER DEFAULT 0,
                    req_total INTEGER,
                    req_bot INTEGER,
                    req_ki INTEGER,
                    req_internal INTEGER,
                    bytes_total INTEGER,
                    max_per_minute INTEGER DEFAULT 0,
                    max_rps INTEGER DEFAULT 0,
                    PRIMARY KEY (ts_hour, dienst, kategorie, requester_group, status_code)
                )
            """)

            cols = [row[1] for row in conn.execute("PRAGMA table_info(stats_hourly)").fetchall()]
            if "max_rps" not in cols:
                conn.execute("ALTER TABLE stats_hourly ADD COLUMN max_rps INTEGER DEFAULT 0")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS ip_hourly (
                    ts_hour TEXT,
                    dienst TEXT,
                    source_date TEXT,
                    ip TEXT,
                    count INTEGER,
                    max_rps INTEGER,
                    PRIMARY KEY (ts_hour, dienst, ip)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS service_minutely (
                    ts_minute TEXT,
                    source_date TEXT,
                    dienst_key TEXT,
                    dienst_name TEXT,
                    kategorie TEXT,
                    req_total INTEGER,
                    req_bot INTEGER,
                    req_ki INTEGER,
                    req_internal INTEGER,
                    bytes_total INTEGER,
                    status_2xx INTEGER,
                    status_3xx INTEGER,
                    status_4xx INTEGER,
                    status_5xx INTEGER,
                    PRIMARY KEY (ts_minute, dienst_key, source_date)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS service_daily (
                    source_date TEXT,
                    dienst_key TEXT,
                    dienst_name TEXT,
                    kategorie TEXT,
                    req_total INTEGER,
                    req_bot INTEGER,
                    req_ki INTEGER,
                    req_internal INTEGER,
                    bytes_total INTEGER,
                    active_minutes INTEGER,
                    observed_minutes INTEGER,
                    max_per_minute INTEGER,
                    max_per_hour INTEGER,
                    PRIMARY KEY (source_date, dienst_key)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS requester_daily (
                    source_date TEXT,
                    dienst_key TEXT,
                    dienst_name TEXT,
                    requester_group TEXT,
                    requester_type TEXT,
                    is_ki INTEGER,
                    req_total INTEGER,
                    PRIMARY KEY (source_date, dienst_key, requester_group, requester_type, is_ki)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS network_daily (
                    source_date TEXT,
                    dienst_key TEXT,
                    dienst_name TEXT,
                    ip_range TEXT,
                    req_total INTEGER,
                    PRIMARY KEY (source_date, dienst_key, ip_range)
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS status_daily (
                    source_date TEXT,
                    dienst_key TEXT,
                    dienst_name TEXT,
                    status_code INTEGER,
                    req_total INTEGER,
                    PRIMARY KEY (source_date, dienst_key, status_code)
                )
            """)

            conn.commit()

    def is_file_processed(self, filename: str, filesize: int | None = None) -> bool:
        with self._connect() as conn:
            if filesize is not None and filesize > 0:
                row = conn.execute(
                    "SELECT 1 FROM processed_files WHERE filename = ? AND filesize = ?",
                    (filename, filesize),
                ).fetchone()
            else:
                # Falls keine Größe bekannt oder Remote-Vorschau: Nur nach Name prüfen
                row = conn.execute(
                    "SELECT 1 FROM processed_files WHERE filename = ?",
                    (filename,),
                ).fetchone()
            return row is not None

    def save_import_batch(self, filename: str, filesize: int, entries, source_date: str, log_variant: str | None = None, parse_errors: int = 0, file_path: str = "remote"):
        # Aggregations for the unified stats_hourly table
        # Key: (ts_hour, dienst, source_date, kategorie, requester_group, status_code)
        stats_hourly_data = defaultdict(lambda: {
            "req_total": 0, "req_bot": 0, "req_ki": 0, "req_internal": 0, "bytes_total": 0, 
            "minutes": defaultdict(int) # To calculate max_per_minute within this bucket
        })
        
        ip_hourly_counts = defaultdict(int)
        ip_hourly_rps = defaultdict(lambda: defaultdict(int))

        # We keep the other daily tables for now as a fallback/secondary source if needed, 
        # but stats_hourly is our new primary source.
        minute_stats = defaultdict(lambda: {
            "req_total": 0, "req_bot": 0, "req_ki": 0, "req_internal": 0, "bytes_total": 0,
            "status_2xx": 0, "status_3xx": 0, "status_4xx": 0, "status_5xx": 0,
        })
        requester_daily = defaultdict(int)
        network_daily = defaultdict(int)
        status_daily = defaultdict(int)

        relevant_entries = 0

        service_hourly_sec_counts = defaultdict(lambda: defaultdict(int))

        for entry in entries:
            if not entry.relevant:
                continue

            relevant_entries += 1
            ts_hour = entry.ts.strftime("%Y-%m-%d %H:00:00")
            ts_minute = entry.ts.strftime("%Y-%m-%d %H:%M:00")
            ts_sec = entry.ts.strftime("%Y-%m-%d %H:%M:%S")
            
            service_hourly_sec_counts[(ts_hour, entry.service_name, source_date)][ts_sec] += 1

            # stats_hourly
            stats_key = (ts_hour, entry.service_name, source_date, entry.category, entry.requester_group, entry.status)
            bucket = stats_hourly_data[stats_key]
            bucket["req_total"] += 1
            bucket["bytes_total"] += entry.bytes_
            bucket["minutes"][ts_minute] += 1
            
            if entry.requester_type in {"bot", "ki_bot"}:
                bucket["req_bot"] += 1
            if entry.is_ki:
                bucket["req_ki"] += 1
            if entry.internal:
                bucket["req_internal"] += 1

            # ip_hourly
            ip_key = (ts_hour, entry.service_name, source_date, entry.ip)
            ip_hourly_counts[ip_key] += 1
            ip_hourly_rps[ip_key][ts_sec] += 1

            # Legacy/Secondary aggregations
            minute_key = (ts_minute, source_date, entry.service_key, entry.service_name, entry.category)
            m_bucket = minute_stats[minute_key]
            m_bucket["req_total"] += 1
            m_bucket["bytes_total"] += entry.bytes_
            if entry.requester_type in {"bot", "ki_bot"}: m_bucket["req_bot"] += 1
            if entry.is_ki: m_bucket["req_ki"] += 1
            if entry.internal: m_bucket["req_internal"] += 1

            status_hundred = entry.status // 100
            if status_hundred == 2: m_bucket["status_2xx"] += 1
            elif status_hundred == 3: m_bucket["status_3xx"] += 1
            elif status_hundred == 4: m_bucket["status_4xx"] += 1
            elif status_hundred == 5: m_bucket["status_5xx"] += 1

            requester_key = (source_date, entry.service_key, entry.service_name, entry.requester_group, entry.requester_type, 1 if entry.is_ki else 0)
            requester_daily[requester_key] += 1

            if entry.ip_range:
                network_key = (source_date, entry.service_key, entry.service_name, entry.ip_range)
                network_daily[network_key] += 1

            status_key = (source_date, entry.service_key, entry.service_name, entry.status)
            status_daily[status_key] += 1

        daily_stats = defaultdict(lambda: {
            "req_total": 0, "req_bot": 0, "req_ki": 0, "req_internal": 0, "bytes_total": 0,
            "active_minutes": 0, "observed_start": None, "observed_end": None,
            "max_per_minute": 0, "hours": defaultdict(int),
        })

        for (ts_minute, day, service_key, service_name, category), values in minute_stats.items():
            minute_dt = datetime.strptime(ts_minute, "%Y-%m-%d %H:%M:00")
            daily_key = (day, service_key, service_name, category)
            bucket = daily_stats[daily_key]
            bucket["req_total"] += values["req_total"]
            bucket["req_bot"] += values["req_bot"]
            bucket["req_ki"] += values["req_ki"]
            bucket["req_internal"] += values["req_internal"]
            bucket["bytes_total"] += values["bytes_total"]
            bucket["active_minutes"] += 1
            bucket["max_per_minute"] = max(bucket["max_per_minute"], values["req_total"])
            if bucket["observed_start"] is None or minute_dt < bucket["observed_start"]: bucket["observed_start"] = minute_dt
            if bucket["observed_end"] is None or minute_dt > bucket["observed_end"]: bucket["observed_end"] = minute_dt
            bucket["hours"][ts_minute[:13]] += values["req_total"]

        with self._connect() as conn:
            # Unified stats_hourly
            stats_hourly_rows = []
            for k, v in stats_hourly_data.items():
                max_pm = max(v["minutes"].values()) if v["minutes"] else 0
                max_rps = max(service_hourly_sec_counts[(k[0], k[1], k[2])].values()) if service_hourly_sec_counts[(k[0], k[1], k[2])] else 0
                stats_hourly_rows.append((
                    k[0], k[1], k[2], k[3], k[4], k[5],
                    v["req_total"], v["req_bot"], v["req_ki"], v["req_internal"], v["bytes_total"], max_pm, max_rps
                ))
            
            conn.executemany("""
                INSERT INTO stats_hourly (
                    ts_hour, dienst, source_date, kategorie, requester_group, status_code,
                    req_total, req_bot, req_ki, req_internal, bytes_total, max_per_minute, max_rps
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ts_hour, dienst, kategorie, requester_group, status_code) DO UPDATE SET
                    req_total = req_total + excluded.req_total,
                    req_bot = req_bot + excluded.req_bot,
                    req_ki = req_ki + excluded.req_ki,
                    req_internal = req_internal + excluded.req_internal,
                    bytes_total = bytes_total + excluded.bytes_total,
                    max_per_minute = MAX(max_per_minute, excluded.max_per_minute),
                    max_rps = MAX(max_rps, excluded.max_rps)
            """, stats_hourly_rows)

            # ip_hourly
            ip_hourly_rows = []
            for (ts_hour, dienst, day, ip), count in ip_hourly_counts.items():
                max_rps = max(ip_hourly_rps[(ts_hour, dienst, day, ip)].values()) if ip_hourly_rps[(ts_hour, dienst, day, ip)] else 0
                ip_hourly_rows.append((ts_hour, dienst, day, ip, count, max_rps))
            
            conn.executemany("""
                INSERT INTO ip_hourly (ts_hour, dienst, source_date, ip, count, max_rps)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(ts_hour, dienst, ip) DO UPDATE SET
                    count = count + excluded.count,
                    max_rps = MAX(max_rps, excluded.max_rps)
            """, ip_hourly_rows)

            # Rest of the tables (Legacy)
            conn.executemany("""
                INSERT INTO service_minutely (
                    ts_minute, source_date, dienst_key, dienst_name, kategorie,
                    req_total, req_bot, req_ki, req_internal, bytes_total,
                    status_2xx, status_3xx, status_4xx, status_5xx
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ts_minute, dienst_key, source_date) DO UPDATE SET
                    req_total = req_total + excluded.req_total,
                    req_bot = req_bot + excluded.req_bot,
                    req_ki = req_ki + excluded.req_ki,
                    req_internal = req_internal + excluded.req_internal,
                    bytes_total = bytes_total + excluded.bytes_total,
                    status_2xx = status_2xx + excluded.status_2xx,
                    status_3xx = status_3xx + excluded.status_3xx,
                    status_4xx = status_4xx + excluded.status_4xx,
                    status_5xx = status_5xx + excluded.status_5xx
            """, [
                (ts_m, d, dk, dn, cat, v["req_total"], v["req_bot"], v["req_ki"], v["req_internal"], v["bytes_total"], v["status_2xx"], v["status_3xx"], v["status_4xx"], v["status_5xx"])
                for (ts_m, d, dk, dn, cat), v in minute_stats.items()
            ])

            service_daily_rows = []
            for (day, service_key, service_name, category), values in daily_stats.items():
                dur = int((values["observed_end"] - values["observed_start"]).total_seconds() / 60) + 1 if values["observed_start"] else 0
                service_daily_rows.append((day, service_key, service_name, category, values["req_total"], values["req_bot"], values["req_ki"], values["req_internal"], values["bytes_total"], values["active_minutes"], dur, values["max_per_minute"], max(values["hours"].values()) if values["hours"] else 0))

            conn.executemany("""
                INSERT INTO service_daily (
                    source_date, dienst_key, dienst_name, kategorie,
                    req_total, req_bot, req_ki, req_internal, bytes_total,
                    active_minutes, observed_minutes, max_per_minute, max_per_hour
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_date, dienst_key) DO UPDATE SET
                    req_total = req_total + excluded.req_total,
                    req_bot = req_bot + excluded.req_bot,
                    req_ki = req_ki + excluded.req_ki,
                    req_internal = req_internal + excluded.req_internal,
                    bytes_total = bytes_total + excluded.bytes_total,
                    active_minutes = MAX(active_minutes, excluded.active_minutes),
                    observed_minutes = MAX(observed_minutes, excluded.observed_minutes),
                    max_per_minute = MAX(max_per_minute, excluded.max_per_minute),
                    max_per_hour = MAX(max_per_hour, excluded.max_per_hour)
            """, service_daily_rows)

            conn.executemany("""
                INSERT INTO requester_daily VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_date, dienst_key, requester_group, requester_type, is_ki) DO UPDATE SET
                    req_total = req_total + excluded.req_total
            """, [ (k[0], k[1], k[2], k[3], k[4], k[5], v) for k, v in requester_daily.items() ])
            
            conn.executemany("""
                INSERT INTO network_daily VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_date, dienst_key, ip_range) DO UPDATE SET
                    req_total = req_total + excluded.req_total
            """, [ (k[0], k[1], k[2], k[3], v) for k, v in network_daily.items() ])
            
            conn.executemany("""
                INSERT INTO status_daily VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_date, dienst_key, status_code) DO UPDATE SET
                    req_total = req_total + excluded.req_total
            """, [ (k[0], k[1], k[2], k[3], v) for k, v in status_daily.items() ])

            conn.execute("INSERT INTO processed_files (filename, filesize, source_date, file_path, log_variant, parsed_entries, relevant_entries, parse_errors) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (filename, filesize, source_date, file_path, log_variant, len(entries), relevant_entries, parse_errors))
            conn.commit()

    def _sanitize_limit(self, filters: dict) -> int:
        try:
            value = int(filters.get("limit", DEFAULT_WEB_LIMIT))
        except Exception:
            value = DEFAULT_WEB_LIMIT
        return max(1, min(value, 5000))

    def _common_filters(self, filters: dict, date_column: str, service_column: str, group_column: str = None, ip_column: str = None):
        where_parts = []
        params = []

        date_from = (filters.get("date_from") or "").strip()
        date_to = (filters.get("date_to") or "").strip()
        dienst = (filters.get("dienst") or "").strip()
        ua_group = (filters.get("ua_group") or "").strip()
        ip = (filters.get("ip") or "").strip()

        if date_from:
            where_parts.append(f"{date_column} >= ?")
            params.append(date_from)

        if date_to:
            where_parts.append(f"{date_column} <= ?")
            params.append(date_to)

        if dienst:
            where_parts.append(f"{service_column} = ?")
            params.append(dienst)
            
        if ua_group and group_column:
            where_parts.append(f"{group_column} LIKE ?")
            params.append(f"%{ua_group}%")
            
        if ip and ip_column:
            where_parts.append(f"{ip_column} LIKE ?")
            params.append(f"%{ip}%")

        where_sql = ""
        if where_parts:
            where_sql = "WHERE " + " AND ".join(where_parts)

        return where_sql, params

    def list_services(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT DISTINCT dienst
                FROM stats_hourly
                UNION
                SELECT DISTINCT dienst_name FROM service_daily
                ORDER BY 1
            """).fetchall()
        return [row[0] for row in rows]

    def query_service_ranking(self, filters: dict) -> list[dict]:
        grain = (filters.get("grain") or "day").strip().lower()
        limit = self._sanitize_limit(filters)

        if grain == "hour":
            period_expr = "ts_hour"
        elif grain == "week":
            period_expr = "strftime('%Y-W%W', ts_hour)"
        elif grain == "month":
            period_expr = "strftime('%Y-%m', ts_hour)"
        else:
            period_expr = "strftime('%Y-%m-%d', ts_hour)"

        where_sql, params = self._common_filters(filters, "source_date", "dienst", "requester_group")

        sql = f"""
            SELECT
                {period_expr} AS zeitraum,
                dienst AS dienst_name,
                kategorie,
                SUM(req_total) AS req_total,
                SUM(req_bot) AS req_bot,
                SUM(req_ki) AS req_ki,
                SUM(req_internal) AS req_internal,
                SUM(bytes_total) AS bytes_total,
                MAX(max_per_minute) AS max_per_minute
            FROM stats_hourly
            {where_sql}
            GROUP BY zeitraum, dienst_name, kategorie
            ORDER BY req_total DESC
            LIMIT ?
        """

        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params + [limit]).fetchall()
        return [dict(row) for row in rows]

    def query_load_peaks(self, filters: dict) -> list[dict]:
        where_sql, params = self._common_filters(filters, "source_date", "dienst")
        
        sql = f"""
            SELECT 
                dienst,
                source_date,
                strftime('%H:00', ts_hour) AS stunde,
                SUM(req_total) AS req_count,
                MAX(max_rps) AS peak_rps
            FROM stats_hourly
            {where_sql}
            GROUP BY dienst, source_date, ts_hour
            ORDER BY req_count DESC
            LIMIT 50
        """
        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def query_avg_per_minute(self, filters: dict) -> list[dict]:
        where_sql, params = self._common_filters(filters, "source_date", "dienst")
        
        sql = f"""
            SELECT 
                dienst,
                source_date AS tag,
                SUM(req_total) AS req_total,
                COUNT(DISTINCT ts_hour) AS aktive_stunden
            FROM stats_hourly
            {where_sql}
            GROUP BY dienst, source_date
        """
        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params).fetchall()
        
        result = []
        for row in rows:
            d = dict(row)
            if d["aktive_stunden"] > 0:
                d["avg_per_minute"] = round(d["req_total"] / (d["aktive_stunden"] * 60), 2)
            else:
                d["avg_per_minute"] = 0
            result.append(d)
            
        result.sort(key=lambda x: x["avg_per_minute"], reverse=True)
        return result

    def query_requester_summary(self, filters: dict) -> list[dict]:
        grain = (filters.get("grain") or "day").strip().lower()
        limit = self._sanitize_limit(filters)

        if grain == "hour":
            period_expr = "ts_hour"
        elif grain == "week":
            period_expr = "strftime('%Y-W%W', ts_hour)"
        elif grain == "month":
            period_expr = "strftime('%Y-%m', ts_hour)"
        else:
            period_expr = "strftime('%Y-%m-%d', ts_hour)"

        where_sql, params = self._common_filters(filters, "source_date", "dienst", "requester_group")

        sql = f"""
            SELECT
                {period_expr} AS zeitraum,
                dienst AS dienst_name,
                requester_group,
                CASE WHEN SUM(req_ki) > 0 THEN 'ki_bot' ELSE 'unknown' END AS requester_type,
                CASE WHEN SUM(req_ki) > 0 THEN 1 ELSE 0 END AS is_ki,
                SUM(req_total) AS req_total
            FROM stats_hourly
            {where_sql}
            GROUP BY zeitraum, dienst_name, requester_group
            ORDER BY req_total DESC
            LIMIT ?
        """

        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params + [limit]).fetchall()

        result = []
        for row in rows:
            item = dict(row)
            item["is_ki"] = "ja" if item["is_ki"] else "nein"
            result.append(item)
        return result

    def query_status_summary(self, filters: dict) -> list[dict]:
        grain = (filters.get("grain") or "day").strip().lower()
        limit = self._sanitize_limit(filters)

        if grain == "hour":
            period_expr = "ts_hour"
        elif grain == "week":
            period_expr = "strftime('%Y-W%W', ts_hour)"
        elif grain == "month":
            period_expr = "strftime('%Y-%m', ts_hour)"
        else:
            period_expr = "strftime('%Y-%m-%d', ts_hour)"

        where_sql, params = self._common_filters(filters, "source_date", "dienst", "requester_group")

        sql = f"""
            SELECT
                {period_expr} AS zeitraum,
                dienst AS dienst_name,
                status_code,
                SUM(req_total) AS req_total
            FROM stats_hourly
            {where_sql}
            GROUP BY zeitraum, dienst_name, status_code
            ORDER BY req_total DESC
            LIMIT ?
        """

        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params + [limit]).fetchall()

        return [dict(row) for row in rows]

    def query_chart_data(self, filters: dict) -> list[dict]:
        grain = (filters.get("grain") or "day").strip().lower()
        
        if grain == "hour":
            period_expr = "ts_hour"
        elif grain == "week":
            period_expr = "strftime('%Y-W%W', ts_hour)"
        elif grain == "month":
            period_expr = "strftime('%Y-%m', ts_hour)"
        else:
            period_expr = "strftime('%Y-%m-%d', ts_hour)"

        where_sql, params = self._common_filters(filters, "source_date", "dienst", "requester_group")

        sql = f"""
            SELECT
                {period_expr} AS zeitraum,
                dienst AS dienst_name,
                SUM(req_total) AS req_total,
                SUM(req_bot) AS req_bot,
                SUM(req_ki) AS req_ki
            FROM stats_hourly
            {where_sql}
            GROUP BY zeitraum, dienst_name
            ORDER BY zeitraum ASC
        """
        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def query_peaks_series(self, filters: dict) -> list[dict]:
        where_sql, params = self._common_filters(filters, "source_date", "dienst")
        
        sql = f"""
            SELECT 
                ts_hour AS zeitraum,
                SUM(req_total) AS req_count,
                MAX(max_rps) AS peak_rps
            FROM stats_hourly
            {where_sql}
            GROUP BY ts_hour
            ORDER BY ts_hour ASC
        """
        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def query_heatmap_data(self, filters: dict) -> list[dict]:
        where_sql, params = self._common_filters(filters, "source_date", "dienst")
        
        # In SQLite: strftime('%w', ...) returns 0-6 (Sunday is 0)
        # We want Mo=0, So=6
        sql = f"""
            SELECT 
                (CAST(strftime('%w', ts_hour) AS INTEGER) + 6) % 7 AS weekday,
                CAST(strftime('%H', ts_hour) AS INTEGER) AS hour,
                SUM(req_total) AS req_total
            FROM stats_hourly
            {where_sql}
            GROUP BY weekday, hour
        """
        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def list_processed_files(self) -> list[dict]:
        with self._connect(row_factory=True) as conn:
            rows = conn.execute("""
                SELECT source_date, filename, log_variant, processed_at
                FROM processed_files
                ORDER BY processed_at DESC
            """).fetchall()
        return [dict(row) for row in rows]

    def get_oldest_source_date(self) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT MIN(source_date) FROM processed_files").fetchone()
            return row[0] if row and row[0] else None

    def delete_by_date(self, source_date: str):
        with self._connect() as conn:
            for table in ["stats_hourly", "status_hourly", "ip_hourly", "processed_files"]:
                try:
                    conn.execute(f"DELETE FROM {table} WHERE source_date = ?", (source_date,))
                except sqlite3.OperationalError:
                    # Falls eine Tabelle (wie status_hourly) nicht existiert
                    pass
            conn.commit()