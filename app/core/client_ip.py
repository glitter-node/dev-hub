"""
app.core.client_ip Docstring
"""
from __future__ import annotations

import re
from ipaddress import IPv6Address, ip_address
from typing import Iterable

from fastapi import Request


def _strip_port(host: str) -> str:
    if not host:
        return host
    host = host.strip()
    if host.startswith("["):
        m = re.match(r"^\[([^\]]+)\](?::\d+)?$", host)
        return m.group(1) if m else host
    if host.count(":") == 1:
        h, maybe_port = host.split(":", 1)
        if maybe_port.isdigit():
            return h
    return host


def _normalize_ip(text: str) -> str | None:
    try:
        ip_obj = ip_address(text)
    except ValueError:
        return None
    if isinstance(ip_obj, IPv6Address) and getattr(ip_obj, "ipv4_mapped", None):
        return str(ip_obj.ipv4_mapped)
    return str(ip_obj)


def _in_any(ip_txt: str, nets: Iterable) -> bool:
    try:
        ip_obj = ip_address(ip_txt)
    except ValueError:
        return False
    for net in nets:
        try:
            if ip_obj in net:
                return True
        except Exception:
            continue
    return False


def get_client_ip(request: Request, trusted_proxy_nets: Iterable, private_or_local_nets: Iterable) -> str | None:
    remote_raw = (request.client.host if request.client else "") or ""
    remote = _normalize_ip(_strip_port(remote_raw.strip())) if remote_raw else None
    if not remote:
        return None

    if not _in_any(remote, trusted_proxy_nets):
        return remote

    xff = request.headers.get("x-forwarded-for", "")
    chain: list[str] = []
    if xff:
        for raw in [p.strip() for p in xff.split(",") if p.strip()]:
            norm = _normalize_ip(_strip_port(raw))
            if norm:
                chain.append(norm)
    else:
        xri = request.headers.get("x-real-ip", "")
        if xri:
            norm = _normalize_ip(_strip_port(xri.strip()))
            if norm:
                chain.append(norm)

    chain.append(remote)

    for hop in reversed(chain):
        if _in_any(hop, trusted_proxy_nets):
            continue
        if _in_any(hop, private_or_local_nets):
            continue
        return hop

    return remote
