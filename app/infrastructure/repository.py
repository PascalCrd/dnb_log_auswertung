import sqlite3
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.infrastructure.settings import DEFAULT_WEB_LIMIT


class AnalyticsRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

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

    def is_file_processed(self, path) -> bool:
        file_path = Path(path)
        if not file_path.exists():
            return False

        size = file_path.stat().st_size
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM processed_files WHERE filename = ? AND filesize = ?",
                (file_path.name, size),
            ).fetchone()
            return row is not None

    def save_import_batch(self, file_path, entries, source_date: str, log_variant: str | None = None, parse_errors: int = 0):
        path_obj = Path(file_path)
        file_size = path_obj.stat().st_size

        minute_stats = defaultdict(lambda: {
            "req_total": 0,
            "req_bot": 0,
            "req_ki": 0,
            "req_internal": 0,
            "bytes_total": 0,
            "status_2xx": 0,
            "status_3xx": 0,
            "status_4xx": 0,
            "status_5xx": 0,
        })
        requester_daily = defaultdict(int)
        network_daily = defaultdict(int)
        status_daily = defaultdict(int)

        relevant_entries = 0

        for entry in entries:
            if not entry.relevant:
                continue

            relevant_entries += 1
            ts_minute = entry.ts.strftime("%Y-%m-%d %H:%M:00")

            minute_key = (
                ts_minute,
                source_date,
                entry.service_key,
                entry.service_name,
                entry.category,
            )
            minute_stats[minute_key]["req_total"] += 1
            minute_stats[minute_key]["bytes_total"] += entry.bytes_

            if entry.requester_type in {"bot", "ki_bot"}:
                minute_stats[minute_key]["req_bot"] += 1
            if entry.is_ki:
                minute_stats[minute_key]["req_ki"] += 1
            if entry.internal:
                minute_stats[minute_key]["req_internal"] += 1

            status_hundred = entry.status // 100
            if status_hundred == 2:
                minute_stats[minute_key]["status_2xx"] += 1
            elif status_hundred == 3:
                minute_stats[minute_key]["status_3xx"] += 1
            elif status_hundred == 4:
                minute_stats[minute_key]["status_4xx"] += 1
            elif status_hundred == 5:
                minute_stats[minute_key]["status_5xx"] += 1

            requester_key = (
                source_date,
                entry.service_key,
                entry.service_name,
                entry.requester_group,
                entry.requester_type,
                1 if entry.is_ki else 0,
            )
            requester_daily[requester_key] += 1

            if entry.ip_range:
                network_key = (
                    source_date,
                    entry.service_key,
                    entry.service_name,
                    entry.ip_range,
                )
                network_daily[network_key] += 1

            status_key = (
                source_date,
                entry.service_key,
                entry.service_name,
                entry.status,
            )
            status_daily[status_key] += 1

        daily_stats = defaultdict(lambda: {
            "req_total": 0,
            "req_bot": 0,
            "req_ki": 0,
            "req_internal": 0,
            "bytes_total": 0,
            "active_minutes": 0,
            "observed_start": None,
            "observed_end": None,
            "max_per_minute": 0,
            "hours": defaultdict(int),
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

            if bucket["observed_start"] is None or minute_dt < bucket["observed_start"]:
                bucket["observed_start"] = minute_dt
            if bucket["observed_end"] is None or minute_dt > bucket["observed_end"]:
                bucket["observed_end"] = minute_dt

            hour_key = ts_minute[:13]
            bucket["hours"][hour_key] += values["req_total"]

        with self._connect() as conn:
            conn.executemany("""
                INSERT OR REPLACE INTO service_minutely (
                    ts_minute, source_date, dienst_key, dienst_name, kategorie,
                    req_total, req_bot, req_ki, req_internal, bytes_total,
                    status_2xx, status_3xx, status_4xx, status_5xx
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                (
                    ts_minute, day, service_key, service_name, category,
                    values["req_total"], values["req_bot"], values["req_ki"], values["req_internal"], values["bytes_total"],
                    values["status_2xx"], values["status_3xx"], values["status_4xx"], values["status_5xx"],
                )
                for (ts_minute, day, service_key, service_name, category), values in minute_stats.items()
            ])

            service_daily_rows = []
            for (day, service_key, service_name, category), values in daily_stats.items():
                observed_start = values["observed_start"]
                observed_end = values["observed_end"]
                if observed_start and observed_end:
                    observed_minutes = int((observed_end - observed_start).total_seconds() / 60) + 1
                else:
                    observed_minutes = 0

                max_per_hour = max(values["hours"].values()) if values["hours"] else 0

                service_daily_rows.append((
                    day,
                    service_key,
                    service_name,
                    category,
                    values["req_total"],
                    values["req_bot"],
                    values["req_ki"],
                    values["req_internal"],
                    values["bytes_total"],
                    values["active_minutes"],
                    observed_minutes,
                    values["max_per_minute"],
                    max_per_hour,
                ))

            conn.executemany("""
                INSERT OR REPLACE INTO service_daily (
                    source_date, dienst_key, dienst_name, kategorie,
                    req_total, req_bot, req_ki, req_internal, bytes_total,
                    active_minutes, observed_minutes, max_per_minute, max_per_hour
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, service_daily_rows)

            conn.executemany("""
                INSERT OR REPLACE INTO requester_daily (
                    source_date, dienst_key, dienst_name, requester_group, requester_type, is_ki, req_total
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, [
                (day, service_key, service_name, requester_group, requester_type, is_ki, total)
                for (day, service_key, service_name, requester_group, requester_type, is_ki), total in requester_daily.items()
            ])

            conn.executemany("""
                INSERT OR REPLACE INTO network_daily (
                    source_date, dienst_key, dienst_name, ip_range, req_total
                )
                VALUES (?, ?, ?, ?, ?)
            """, [
                (day, service_key, service_name, ip_range, total)
                for (day, service_key, service_name, ip_range), total in network_daily.items()
            ])

            conn.executemany("""
                INSERT OR REPLACE INTO status_daily (
                    source_date, dienst_key, dienst_name, status_code, req_total
                )
                VALUES (?, ?, ?, ?, ?)
            """, [
                (day, service_key, service_name, status_code, total)
                for (day, service_key, service_name, status_code), total in status_daily.items()
            ])

            conn.execute("""
                INSERT INTO processed_files (
                    filename, filesize, source_date, file_path, log_variant,
                    parsed_entries, relevant_entries, parse_errors
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                path_obj.name,
                file_size,
                source_date,
                str(path_obj),
                log_variant,
                len(entries),
                relevant_entries,
                parse_errors,
            ))

            conn.commit()

    def _sanitize_limit(self, filters: dict) -> int:
        try:
            value = int(filters.get("limit", DEFAULT_WEB_LIMIT))
        except Exception:
            value = DEFAULT_WEB_LIMIT
        return max(1, min(value, 5000))

    def _common_filters(self, filters: dict, date_column: str, service_column: str):
        where_parts = []
        params = []

        date_from = (filters.get("date_from") or "").strip()
        date_to = (filters.get("date_to") or "").strip()
        dienst = (filters.get("dienst") or "").strip()

        if date_from:
            where_parts.append(f"{date_column} >= ?")
            params.append(date_from)

        if date_to:
            where_parts.append(f"{date_column} <= ?")
            params.append(date_to)

        if dienst:
            where_parts.append(f"{service_column} = ?")
            params.append(dienst)

        where_sql = ""
        if where_parts:
            where_sql = "WHERE " + " AND ".join(where_parts)

        return where_sql, params

    def list_services(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT DISTINCT dienst_name
                FROM service_daily
                ORDER BY dienst_name
            """).fetchall()
        return [row[0] for row in rows]

    def query_service_ranking(self, filters: dict) -> list[dict]:
        grain = (filters.get("grain") or "day").strip().lower()
        limit = self._sanitize_limit(filters)

        allowed_sort = {
            "zeitraum": "zeitraum",
            "dienst_name": "dienst_name",
            "kategorie": "kategorie",
            "req_total": "req_total",
            "req_bot": "req_bot",
            "req_ki": "req_ki",
            "req_internal": "req_internal",
            "bytes_total": "bytes_total",
            "max_per_minute": "max_per_minute",
            "max_per_hour": "max_per_hour",
            "avg_per_minute_observed": "avg_per_minute_observed",
        }

        sort_by = filters.get("sort_by") or "req_total"
        sort_dir = (filters.get("sort_dir") or "desc").lower()
        if sort_by not in allowed_sort:
            sort_by = "req_total"
        if sort_dir not in {"asc", "desc"}:
            sort_dir = "desc"

        if grain == "week":
            period_expr = "substr(source_date, 1, 4) || '-KW' || printf('%02d', CAST(strftime('%W', source_date) AS INTEGER))"
        elif grain == "month":
            period_expr = "substr(source_date, 1, 7)"
        else:
            period_expr = "source_date"

        where_sql, params = self._common_filters(filters, "source_date", "dienst_name")

        sql = f"""
            SELECT
                {period_expr} AS zeitraum,
                dienst_name,
                kategorie,
                SUM(req_total) AS req_total,
                SUM(req_bot) AS req_bot,
                SUM(req_ki) AS req_ki,
                SUM(req_internal) AS req_internal,
                SUM(bytes_total) AS bytes_total,
                MAX(max_per_minute) AS max_per_minute,
                MAX(max_per_hour) AS max_per_hour,
                ROUND(CAST(SUM(req_total) AS REAL) / NULLIF(SUM(observed_minutes), 0), 2) AS avg_per_minute_observed
            FROM service_daily
            {where_sql}
            GROUP BY zeitraum, dienst_name, kategorie
            ORDER BY {allowed_sort[sort_by]} {sort_dir}, dienst_name ASC
            LIMIT ?
        """

        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params + [limit]).fetchall()

        return [dict(row) for row in rows]

    def query_requester_summary(self, filters: dict) -> list[dict]:
        grain = (filters.get("grain") or "day").strip().lower()
        limit = self._sanitize_limit(filters)

        allowed_sort = {
            "zeitraum": "zeitraum",
            "dienst_name": "dienst_name",
            "requester_group": "requester_group",
            "requester_type": "requester_type",
            "req_total": "req_total",
        }

        sort_by = filters.get("sort_by") or "req_total"
        sort_dir = (filters.get("sort_dir") or "desc").lower()
        if sort_by not in allowed_sort:
            sort_by = "req_total"
        if sort_dir not in {"asc", "desc"}:
            sort_dir = "desc"

        if grain == "week":
            period_expr = "substr(source_date, 1, 4) || '-KW' || printf('%02d', CAST(strftime('%W', source_date) AS INTEGER))"
        elif grain == "month":
            period_expr = "substr(source_date, 1, 7)"
        else:
            period_expr = "source_date"

        where_sql, params = self._common_filters(filters, "source_date", "dienst_name")

        sql = f"""
            SELECT
                {period_expr} AS zeitraum,
                dienst_name,
                requester_group,
                requester_type,
                is_ki,
                SUM(req_total) AS req_total
            FROM requester_daily
            {where_sql}
            GROUP BY zeitraum, dienst_name, requester_group, requester_type, is_ki
            ORDER BY {allowed_sort[sort_by]} {sort_dir}, dienst_name ASC, requester_group ASC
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

        allowed_sort = {
            "zeitraum": "zeitraum",
            "dienst_name": "dienst_name",
            "status_code": "status_code",
            "req_total": "req_total",
        }

        sort_by = filters.get("sort_by") or "req_total"
        sort_dir = (filters.get("sort_dir") or "desc").lower()
        if sort_by not in allowed_sort:
            sort_by = "req_total"
        if sort_dir not in {"asc", "desc"}:
            sort_dir = "desc"

        if grain == "week":
            period_expr = "substr(source_date, 1, 4) || '-KW' || printf('%02d', CAST(strftime('%W', source_date) AS INTEGER))"
        elif grain == "month":
            period_expr = "substr(source_date, 1, 7)"
        else:
            period_expr = "source_date"

        where_sql, params = self._common_filters(filters, "source_date", "dienst_name")

        sql = f"""
            SELECT
                {period_expr} AS zeitraum,
                dienst_name,
                status_code,
                SUM(req_total) AS req_total
            FROM status_daily
            {where_sql}
            GROUP BY zeitraum, dienst_name, status_code
            ORDER BY {allowed_sort[sort_by]} {sort_dir}, dienst_name ASC, status_code ASC
            LIMIT ?
        """

        with self._connect(row_factory=True) as conn:
            rows = conn.execute(sql, params + [limit]).fetchall()

        return [dict(row) for row in rows]

    def list_processed_files(self) -> list[dict]:
        with self._connect(row_factory=True) as conn:
            rows = conn.execute("""
                SELECT source_date, filename, log_variant, processed_at
                FROM processed_files
                ORDER BY processed_at DESC
            """).fetchall()
        return [dict(row) for row in rows]