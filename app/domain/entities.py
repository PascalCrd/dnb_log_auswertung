from datetime import datetime

from app.domain.ip_utils import is_internal_ip
from app.domain.requester_classification import identify_requester
from app.domain.service_catalog import identify_service


class LogEntry:
    __slots__ = (
        "vhost",
        "ip",
        "ts",
        "method",
        "path",
        "status",
        "bytes_",
        "user_agent",
        "duration",
        "local_ip",
        "service_key",
        "service_name",
        "category",
        "bot_name",
        "is_ki",
        "internal",
        "requester_group",
        "requester_type",
        "ip_range",
        "relevant",
    )

    def __init__(
        self,
        vhost: str,
        ip: str,
        ts: datetime,
        method: str,
        path: str,
        status: int,
        bytes_: int,
        user_agent: str,
        duration: int,
        local_ip: str,
    ):
        self.vhost = vhost or "-"
        self.ip = ip or None
        self.ts = ts
        self.method = method or "-"
        self.path = path or "-"
        self.status = status or 0
        self.bytes_ = bytes_ or 0
        self.user_agent = user_agent or "-"
        self.duration = duration or 0
        self.local_ip = local_ip or "-"

        self.service_key, self.service_name, self.category = identify_service(self.vhost, self.path)
        self.internal = is_internal_ip(self.ip)

        if self.internal:
            self.bot_name = None
            self.is_ki = False
            self.requester_group = "intern"
            self.requester_type = "internal"
        else:
            self.requester_group, self.requester_type, self.is_ki = identify_requester(self.user_agent)
            self.bot_name = self.requester_group if self.requester_type in {"bot", "ki_bot"} else None

        self.ip_range = self._build_ip_range(self.ip)
        self.relevant = self.service_name != "Unbekannt"

    @staticmethod
    def _build_ip_range(ip: str | None) -> str | None:
        if not ip:
            return None

        parts = ip.split(".")
        if len(parts) == 4 and all(part.isdigit() for part in parts):
            return f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"

        return None