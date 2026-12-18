"""Guard against server-side request forgery when fetching user-supplied URLs."""
import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeURLError(ValueError):
    pass


def _is_public(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    if addr.version == 6 and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return addr.is_global and not addr.is_multicast


async def assert_public_http_url(url: str) -> None:
    """Raise UnsafeURLError unless url is http(s) and every resolved address is public.

    Blocks loopback, private (10/8, 172.16/12, 192.168/16, docker networks),
    link-local (cloud metadata 169.254.169.254) and other reserved ranges.
    """
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise UnsafeURLError("Only http(s) URLs with a host are allowed")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise UnsafeURLError(f"Cannot resolve host {parts.hostname}") from e
    if not infos or not all(_is_public(info[4][0]) for info in infos):
        raise UnsafeURLError("URL points to a private or reserved address")
