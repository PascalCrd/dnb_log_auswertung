from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceDefinition:
    key: str
    name: str
    category: str
    host_contains: tuple[str, ...] = ()
    path_startswith: tuple[str, ...] = ()
    path_contains: tuple[str, ...] = ()


REQUIRED_SERVICES = [
    ServiceDefinition(
        key="dnb_info",
        name="d-nb.info",
        category="Resolver / Metadaten",
        host_contains=("d-nb.info",),
    ),
    ServiceDefinition(
        key="deposit_dnb",
        name="deposit.dnb.de",
        category="Digitale Objekte",
        host_contains=("deposit.dnb.de",),
    ),
    ServiceDefinition(
        key="portal_dnb",
        name="portal.dnb.de",
        category="Katalog",
        host_contains=("portal.dnb.de",),
    ),
    ServiceDefinition(
        key="zdb_katalog",
        name="zdb-katalog.de",
        category="Katalog",
        host_contains=("zdb-katalog.de",),
    ),
    ServiceDefinition(
        key="katalog_dnb",
        name="katalog.dnb.de",
        category="Katalog",
        host_contains=("katalog.dnb.de",),
    ),
    ServiceDefinition(
        key="nbn_resolving",
        name="nbn-resolving.org",
        category="Resolver",
        host_contains=("nbn-resolving.org",),
    ),
    ServiceDefinition(
        key="entityfacts",
        name="Entity Facts",
        category="Metadatendienst",
        host_contains=("hub.culturegraph.org",),
        path_startswith=("/entityfacts",),
        path_contains=("/entityfacts",),
    ),
    ServiceDefinition(
        key="culturegraph_hub",
        name="hub.culturegraph.org",
        category="Katalog / Metadaten",
        host_contains=("hub.culturegraph.org",),
    ),
    ServiceDefinition(
        key="sparql_dnb",
        name="sparql.dnb.de",
        category="SPARQL",
        host_contains=("sparql.dnb.de",),
    ),
    ServiceDefinition(
        key="oai_dnb",
        name="services.dnb.de/oai",
        category="Schnittstelle",
        host_contains=("services.dnb.de",),
        path_startswith=("/oai",),
        path_contains=("/oai",),
    ),
    ServiceDefinition(
        key="sru_dnb",
        name="services.dnb.de/sru",
        category="Schnittstelle",
        host_contains=("services.dnb.de",),
        path_startswith=("/sru",),
        path_contains=("/sru",),
    ),
    ServiceDefinition(
        key="gvr_dnb",
        name="services.dnb.de/fize-service/gvr",
        category="Schnittstelle",
        host_contains=("services.dnb.de",),
        path_startswith=("/fize-service/gvr",),
        path_contains=("/fize-service/gvr",),
    ),
    ServiceDefinition(
        key="ld_zdb_services",
        name="ld.zdb-services.de/resource",
        category="Linked Data",
        host_contains=("ld.zdb-services.de",),
        path_startswith=("/resource",),
        path_contains=("/resource",),
    ),
    ServiceDefinition(
        key="rb_dnb",
        name="rb.dnb.de",
        category="Katalog / E-Paper",
        host_contains=("rb.dnb.de",),
    ),
]

ADDITIONAL_SERVICES = [
    ServiceDefinition(
        key="opac_dnb",
        name="opac.dnb.de",
        category="Katalog",
        host_contains=("opac.dnb.de",),
    ),
    ServiceDefinition(
        key="zdb_services",
        name="zdb-services.de",
        category="Schnittstelle",
        host_contains=("zdb-services.de",),
    ),
    ServiceDefinition(
        key="data_dnb",
        name="data.dnb.de",
        category="Linked Data",
        host_contains=("data.dnb.de",),
    ),
]

ALL_SERVICES = REQUIRED_SERVICES + ADDITIONAL_SERVICES


def _normalize_host(vhost: str | None) -> str:
    if not vhost:
        return ""
    host = vhost.strip().lower()
    if ":" in host and not host.startswith("["):
        host = host.split(":", 1)[0]
    return host


def _normalize_path(path: str | None) -> str:
    if not path:
        return ""
    return path.strip().lower()


def _matches(service: ServiceDefinition, host: str, path: str) -> bool:
    if service.host_contains and not any(part in host for part in service.host_contains):
        return False

    if service.path_startswith and not any(path.startswith(part) for part in service.path_startswith):
        return False

    if service.path_contains and not any(part in path for part in service.path_contains):
        return False

    return True


def identify_service(vhost: str | None, path: str | None) -> tuple[str, str, str]:
    host = _normalize_host(vhost)
    request_path = _normalize_path(path)

    if not host or host == "-":
        return "unknown", "Unbekannt", "Unbekannt"

    for service in ALL_SERVICES:
        if _matches(service, host, request_path):
            return service.key, service.name, service.category

    return host, host, "Unbekannt"


def get_required_service_names() -> list[str]:
    return [service.name for service in REQUIRED_SERVICES]


def get_all_service_names() -> list[str]:
    names = []
    seen = set()

    for service in ALL_SERVICES:
        if service.name not in seen:
            names.append(service.name)
            seen.add(service.name)

    return names