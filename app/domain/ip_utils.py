import ipaddress


def is_internal_ip(ip: str | None) -> bool:
    if not ip or ip == "-":
        return False
    try:
        addr = ipaddress.ip_address(ip)
        return bool(
            addr.is_private
            or addr.is_loopback
            or addr.is_link_local
            or addr.is_reserved
        )
    except ValueError:
        return False


def anonymize_ip_range(ip: str | None) -> str | None:
    if not ip or ip == "-":
        return None

    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return None

    if addr.version == 4:
        network = ipaddress.ip_network(f"{ip}/24", strict=False)
        return str(network)

    network = ipaddress.ip_network(f"{ip}/48", strict=False)
    return str(network)