"""Resolve a throttle source without trusting arbitrary proxy headers."""
import ipaddress
import os

from app.auth.accounts import AccountError


def login_source(headers, peer):
    if os.environ.get("VERCEL"):
        # Vercel supplies this header. Do not use a client-controlled leftmost
        # X-Forwarded-For value or silently group everyone behind the proxy.
        value = headers.get("X-Vercel-Forwarded-For", "")
    else:
        value = peer[0]
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        raise AccountError("Unable to identify the login request source.") from None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return str(address)
