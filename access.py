"""IP allow-listing for the private parts of the app (campaign portal and /admin).

Set ALLOWED_IPS to a comma-separated list of IPs/CIDRs (e.g. "192.168.9.0/24,10.0.0.5").
When set, every path except the public hosted pages (/p/...) and /healthz is only served
to direct connections from those addresses. Requests that arrive through a reverse proxy
(any forwarding header present) are refused even if the proxy's own IP is in the list, so
the private pages are never reachable through the public domain.
When ALLOWED_IPS is empty, nothing is restricted.
"""

import ipaddress
import logging
import os
from typing import Optional, Union

from fastapi import Request
from fastapi.responses import PlainTextResponse

logger = logging.getLogger(__name__)

Network = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]

PUBLIC_PREFIXES = ("/p/",)
PUBLIC_PATHS = ("/healthz",)
PROXY_HEADERS = (b"x-forwarded-for", b"x-forwarded-host", b"x-real-ip", b"forwarded")


def parse_allowed_ips(value: str) -> list[Network]:
    networks: list[Network] = []
    for item in value.replace(";", ",").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            raise ValueError(f"ALLOWED_IPS: invalid IP or CIDR {item!r}")
    return networks


ALLOWED_NETWORKS = parse_allowed_ips(os.getenv("ALLOWED_IPS", ""))
if ALLOWED_NETWORKS:
    logger.info("Private pages restricted to: %s", ", ".join(map(str, ALLOWED_NETWORKS)))


def is_public_path(path: str) -> bool:
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


def ip_allowed(ip: Optional[str], networks: list[Network]) -> bool:
    if not ip:
        return False
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return any(addr in net for net in networks)


def via_proxy(request: Request) -> bool:
    return any(name in PROXY_HEADERS for name, _ in request.scope.get("headers", []))


def check_access(request: Request, networks: list[Network]) -> Optional[PlainTextResponse]:
    """Return a 404 response if the request must be refused, else None."""
    if not networks or is_public_path(request.url.path):
        return None
    client_ip = request.client.host if request.client else None
    if via_proxy(request) or not ip_allowed(client_ip, networks):
        logger.info("Blocked %s %s from %s", request.method, request.url.path, client_ip)
        return PlainTextResponse("Not Found", status_code=404)
    return None
