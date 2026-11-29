import os
import re
import json
import logging
import threading
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from pathlib import Path
from collections.abc import Iterable

from fastapi import HTTPException, Request
from fastapi.responses import PlainTextResponse

import _conf_ as const


logger = logging.getLogger(__name__)

INTERNAL_IP_RANGES = (
    ip_network("127.0.0.0/8"),
    ip_network("10.11.12.0/24"),
    ip_network("::1/128"),
)

_BLOCKS_LOCK = threading.Lock()
_BLOCKS_MTIME = None
BLOCKED_NETS = ()

_DENY_RE = re.compile(
    r"""
    (?ix)
    (?:
        ^/(?:app|venv|\.venv|\.vscode)(?:/|$)
      | ^/data/config(?:/|$)
      | (?:^|/)
        (?:
            \.env(?:\.[^/]+)?
          | \.(?:git|hg|svn)(?:/|$)
          | \.(?:DS_Store|htaccess|htpasswd)$
          | \.aws/credentials$
          | \.ssh/(?:id_rsa|id_ed25519|authorized_keys|known_hosts)$
          | (?:_conf_|_config)\.py$
          | .*?\.(?:py|pyc|pyo)$
          | .*?\.(?:log|bak|old|swp|tmp|orig|save)$
          | .*?\~
          | .*?\.(?:sql|sqlite|sqlite3|db)$
          | .*?\.(?:pem|key|p12|pfx|kdbx)$
        )
        (?:$|/)
    )
    """.strip()
)


def normalize_client_ip(ip_str: str) -> IPv4Address | IPv6Address:
    if not isinstance(ip_str, str) or not ip_str or "%" in ip_str:
        raise ValueError("Invalid client IP")

    address = ip_address(ip_str)

    if isinstance(address, IPv6Address):
        if address.ipv4_mapped is not None:
            return address.ipv4_mapped

    return address


def _parse_nets(items: Iterable[str]):
    nets = set()

    for raw in items:
        if not isinstance(raw, str):
            raise ValueError("Blocklist entries must be strings")

        value = raw.replace("\ufeff", "").replace("\u200b", "").strip()

        if not value:
            raise ValueError("Empty blocklist entry")

        if "%" in value:
            raise ValueError("Scoped IP addresses are not allowed")

        network = ip_network(value, strict=True)

        if network.version == 6 and network.prefixlen >= 96:
            mapped = network.network_address.ipv4_mapped

            if mapped is not None:
                network = ip_network(
                    f"{mapped}/{network.prefixlen - 96}",
                    strict=True,
                )

        if network.prefixlen == 0:
            raise ValueError("Unrestricted network blocking is not allowed")

        nets.add(network)

    return tuple(
        sorted(
            nets,
            key=lambda net: (
                net.version,
                int(net.network_address),
                net.prefixlen,
            ),
        )
    )


def load_blocked_nets_from_json(path: str | os.PathLike):
    with open(path, "r", encoding="utf-8-sig") as file:
        entries = json.load(file)

    if not isinstance(entries, list):
        raise ValueError("Blocklist must be a JSON array")

    return _parse_nets(entries)


def _file_signature(path: Path):
    stat = path.stat()

    return (
        stat.st_mtime_ns,
        stat.st_size,
        stat.st_ino,
    )


def _load_blocks():
    items = const.BLOCK_IP

    if isinstance(items, (list, tuple)):
        return _parse_nets(items), None

    if not isinstance(items, (str, os.PathLike)):
        raise ValueError("Invalid blocklist configuration")

    path = Path(items)

    before = _file_signature(path)
    nets = load_blocked_nets_from_json(path)
    after = _file_signature(path)

    if before != after:
        raise RuntimeError("Blocklist changed during loading")

    return nets, after


def _refresh_blocks():
    global BLOCKED_NETS, _BLOCKS_MTIME

    nets, signature = _load_blocks()

    with _BLOCKS_LOCK:
        BLOCKED_NETS = nets
        _BLOCKS_MTIME = signature

    logger.info(
        "[block_ip] refreshed: entries=%d",
        len(nets),
    )


def _watch_blocks(
    stop_event: threading.Event,
    interval: int = 5,
):
    items = const.BLOCK_IP

    if isinstance(items, (list, tuple)):
        return

    path = Path(items)
    last_error = None

    while not stop_event.wait(interval):
        try:
            signature = _file_signature(path)

            with _BLOCKS_LOCK:
                current_signature = _BLOCKS_MTIME

            if signature != current_signature:
                _refresh_blocks()

            if last_error is not None:
                logger.info("[block_ip] watcher recovered")

            last_error = None

        except Exception as exc:
            error = (type(exc).__name__, str(exc))

            if error != last_error:
                logger.error(
                    "[block_ip] refresh failed: %s",
                    type(exc).__name__,
                )

                last_error = error


def _address_in_networks(address, networks) -> bool:
    mapped_address = None

    if isinstance(address, IPv4Address):
        mapped_address = IPv6Address(
            (0xFFFF << 32) | int(address)
        )

    for network in networks:
        if address.version == network.version:
            if address in network:
                return True

        elif mapped_address is not None and network.version == 6:
            if mapped_address in network:
                return True

    return False


def is_blocked_ip(ip_str: str) -> bool:
    address = normalize_client_ip(ip_str)

    with _BLOCKS_LOCK:
        networks = BLOCKED_NETS

    return _address_in_networks(address, networks)


def is_internal_ip(ip_str: str) -> bool:
    try:
        address = normalize_client_ip(ip_str)

        return _address_in_networks(
            address,
            INTERNAL_IP_RANGES,
        )

    except ValueError:
        return False


def is_trusted_bot(user_agent: str) -> bool:
    return bool(user_agent) and any(
        bot.lower() in user_agent.lower()
        for bot in const.TRUSTED_BOTS
    )


_RESTRICTED_RESOURCE_PATHS = frozenset((
    "/robots.txt",
    "/sitemap.xml",
    "/sitemap-content.xml",
))


def is_restricted_resource(path: str) -> bool:
    return path in _RESTRICTED_RESOURCE_PATHS

async def validate_client_ip(request: Request, call_next):
    if request.client is None:
        return PlainTextResponse(
            "Client IP unavailable",
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )

    try:
        address = normalize_client_ip(request.client.host)

    except ValueError:
        logger.warning("[block_ip] invalid client IP")

        return PlainTextResponse(
            "Invalid client IP",
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )

    client_ip = str(address)
    request.state.client_ip = client_ip

    if is_blocked_ip(client_ip):
        logger.warning(
            "[block_ip] denied: ip=%s",
            client_ip,
        )

        return PlainTextResponse(
            "Forbidden",
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )

    return await call_next(request)


async def deny_sensitive_paths(request: Request, call_next):
    path = request.url.path

    if _DENY_RE.search(path.rstrip("/")):
        logger.warning(
            "[sensitive_path] denied: ip=%s path=%r",
            getattr(request.state, "client_ip", "unknown"),
            path[:1024],
        )

        return PlainTextResponse(
            "Not Found",
            status_code=404,
            headers={"Cache-Control": "no-store"},
        )

    return await call_next(request)


async def verify_request(request: Request) -> bool:
    client_ip = getattr(request.state, "client_ip", None)

    if client_ip is None:
        raise HTTPException(
            status_code=400,
            detail="Client IP unavailable",
        )

    if is_blocked_ip(client_ip):
        return False

    if is_internal_ip(client_ip):
        return True

    user_agent = request.headers.get("user-agent", "")

    return is_trusted_bot(user_agent)


async def restrict_shared_resources(request: Request, call_next):
    path = request.url.path
    restricted = is_restricted_resource(path)

    if restricted and not await verify_request(request):
        logger.info(
            "[resource_access] denied: ip=%s path=%r",
            getattr(request.state, "client_ip", "unknown"),
            path[:1024],
        )

        return PlainTextResponse(
            "Not Found",
            status_code=404,
            headers={"Cache-Control": "no-store"},
        )

    response = await call_next(request)

    if restricted:
        response.headers["Cache-Control"] = (
            "private, no-store"
            if response.status_code < 400
            else "no-store"
        )

    return response
