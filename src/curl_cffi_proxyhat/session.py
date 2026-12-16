"""Route curl_cffi requests through the ProxyHat residential gateway.

``curl_cffi`` mirrors the ``requests`` API but impersonates a real browser's
TLS/JA3 and HTTP2 fingerprint, so scrapers look like Chrome/Safari instead of
Python. This module keeps that impersonation and adds ProxyHat residential IPs:

- :class:`ProxyHatSession` subclasses ``curl_cffi.requests.Session`` — the deep
  hook. It resolves your ProxyHat credentials, builds the gateway proxy URL with
  the SDK's targeting grammar, and hands both the proxy and an ``impersonate``
  default to the base session. Every request the session makes is then routed
  through ProxyHat with a browser fingerprint.
- :func:`proxyhat_proxies` returns a plain ``{"http": url, "https": url}`` dict
  for any curl_cffi call (or the module-level ``curl_cffi.get(..., proxies=...)``)
  when you don't want a whole session.

Sticky vs rotating:

- ``sticky="30m"`` (default) / ``sticky=True`` pins one residential IP for the
  whole session — cookies and fingerprint stay coherent across requests.
- ``sticky=False`` (or ``None``) rotates: the gateway hands out a fresh
  residential IP on every connection.
- ``sticky="2h"`` sets a custom session lifetime.
"""

from __future__ import annotations

from typing import Any

from curl_cffi.requests import Session
from proxyhat import build_connection_url

from curl_cffi_proxyhat._resolve import require_region_for_city, resolve_credentials

# Sticky by default: pin one residential IP for the session so a scraper's
# cookies and TLS fingerprint stay consistent across requests.
DEFAULT_STICKY = "30m"
# curl_cffi's whole point is looking like a real browser; default to Chrome and
# let the caller override (or pass ``impersonate=None`` for a plain TLS stack).
DEFAULT_IMPERSONATE = "chrome"


def proxyhat_proxies(
    *,
    api_key: str | None = None,
    username: str | None = None,
    password: str | None = None,
    sub_user: str | None = None,
    country: str | None = None,
    region: str | None = None,
    city: str | None = None,
    sticky: bool | str | None = DEFAULT_STICKY,
    filter: str | None = None,
    protocol: str = "http",
) -> dict[str, str]:
    """Return a ``{"http": url, "https": url}`` proxy dict for the ProxyHat gateway.

    Hand it to any curl_cffi call via ``proxies=`` (module-level
    ``curl_cffi.get(url, proxies=...)`` or a plain ``Session``). The URL is
    ``http://<user>-country-us-sid-<id>-ttl-30m:<pass>@gate.proxyhat.com:8080``
    (or ``socks5://…:1080`` when ``protocol="socks5"``).

    Sticky vs rotating and geo/quality targeting behave exactly as on
    :class:`ProxyHatSession`.
    """
    user, pw = resolve_credentials(
        api_key=api_key,
        username=username,
        password=password,
        sub_user=sub_user,
    )
    require_region_for_city(region, city)
    url = build_connection_url(
        username=user,
        password=pw,
        country=country,
        region=region,
        city=city,
        sticky=sticky,
        filter=filter,
        protocol=protocol,
    )
    return {"http": url, "https": url}


class ProxyHatSession(Session):
    """A ``curl_cffi.requests.Session`` pre-wired to the ProxyHat gateway.

    Drop-in for ``curl_cffi.requests.Session``: same methods (``get``, ``post``,
    ``request``, …) and the same TLS impersonation, but every request goes out
    through a ProxyHat residential IP. Credentials resolve from ``api_key`` /
    ``username`` + ``password`` (or the matching ``PROXYHAT_*`` env vars) via the
    official ``proxyhat`` SDK.

    ```python
    from curl_cffi_proxyhat import ProxyHatSession

    with ProxyHatSession(country="us", impersonate="chrome") as s:
        print(s.get("https://tls.browserleaks.com/json").json())
    ```

    Extra keyword arguments (``headers``, ``timeout``, ``verify``, ``cookies``,
    …) are forwarded to ``curl_cffi.requests.Session`` unchanged, so anything the
    base session accepts works here too. A per-request ``proxies=`` /
    ``impersonate=`` still overrides the session default, just like upstream.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        username: str | None = None,
        password: str | None = None,
        sub_user: str | None = None,
        country: str | None = None,
        region: str | None = None,
        city: str | None = None,
        sticky: bool | str | None = DEFAULT_STICKY,
        filter: str | None = None,
        protocol: str = "http",
        impersonate: Any = DEFAULT_IMPERSONATE,
        **session_kwargs: Any,
    ) -> None:
        proxies = proxyhat_proxies(
            api_key=api_key,
            username=username,
            password=password,
            sub_user=sub_user,
            country=country,
            region=region,
            city=city,
            sticky=sticky,
            filter=filter,
            protocol=protocol,
        )
        super().__init__(proxies=proxies, impersonate=impersonate, **session_kwargs)
