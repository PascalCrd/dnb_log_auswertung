import bz2
import gzip
import re
from datetime import datetime
from pathlib import Path

from app.domain.entities import LogEntry

LOG_RE = re.compile(
    r'^(\S+)\s+'
    r'(\S+)\s+'
    r'\S+\s+\S+\s+'
    r'\[([^\]]+)\]\s+'
    r'"([^"]*?)"\s+'
    r'(\d{3})\s+'
    r'(\S+)\s+'
    r'"([^"]*?)"\s+'
    r'"([^"]*?)"'
    r'(.*)$'
)

LOCAL_IP_RE = re.compile(r"LOCAL_IP=(\S+)")
DURATION_RE = re.compile(r"DURATION=(\d+)")
TS_FMT = "%d/%b/%Y:%H:%M:%S %z"


def _parse_timestamp(value: str):
    try:
        return datetime.strptime(value, TS_FMT)
    except Exception:
        return None


def _open_log(path: Path):
    value = str(path).lower()
    if value.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    if value.endswith(".bz2"):
        return bz2.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def read_log_file(path: Path) -> tuple[list[LogEntry], int]:
    with _open_log(path) as handle:
        return _read_entries(handle)


def read_log_stream(stream, filename: str) -> tuple[list[LogEntry], int]:
    value = filename.lower()
    if value.endswith(".gz"):
        handle = gzip.open(stream, "rt", encoding="utf-8", errors="replace")
    elif value.endswith(".bz2"):
        handle = bz2.open(stream, "rt", encoding="utf-8", errors="replace")
    else:
        # Assuming stream is already bytes or text
        # If it's a raw response stream from requests, we might need to wrap it
        import io
        if isinstance(stream, (bytes, bytearray)):
            stream = io.BytesIO(stream)

        # We need to decide if we want to handle the stream as text or bytes
        # requests.Response.raw is a binary stream
        try:
            handle = io.TextIOWrapper(stream, encoding="utf-8", errors="replace")
        except Exception:
            handle = stream # hope it's already text

    try:
        return _read_entries(handle)
    finally:
        if handle != stream:
            handle.close()


def _read_entries(handle) -> tuple[list[LogEntry], int]:
    entries: list[LogEntry] = []
    errors = 0

    for raw_line in handle:
        line = raw_line.rstrip("\n")
        if not line:
            continue

        match = LOG_RE.match(line)
        if not match:
            errors += 1
            continue

        ts = _parse_timestamp(match.group(3))
        if ts is None:
            errors += 1
            continue

        request_parts = match.group(4).split()
        method = request_parts[0] if len(request_parts) > 0 else "-"
        req_path = request_parts[1] if len(request_parts) > 1 else "/"

        try:
            bytes_value = int(match.group(6))
        except Exception:
            bytes_value = 0

        rest = match.group(9)

        local_ip_match = LOCAL_IP_RE.search(rest)
        local_ip = local_ip_match.group(1) if local_ip_match else "-"

        duration_match = DURATION_RE.search(rest)
        duration = int(duration_match.group(1)) if duration_match else 0

        entries.append(
            LogEntry(
                vhost=match.group(1),
                ip=match.group(2),
                ts=ts,
                method=method,
                path=req_path,
                status=int(match.group(5)),
                bytes_=bytes_value,
                user_agent=match.group(8),
                duration=duration,
                local_ip=local_ip,
            )
        )

    return entries, errors