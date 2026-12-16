"""curl-cffi-proxyhat — route curl_cffi (TLS-impersonating) requests through ProxyHat residential proxies."""

from curl_cffi_proxyhat._resolve import ProxyHatConfigError, resolve_credentials
from curl_cffi_proxyhat.session import ProxyHatSession, proxyhat_proxies

__all__ = [
    "ProxyHatConfigError",
    "ProxyHatSession",
    "proxyhat_proxies",
    "resolve_credentials",
]
__version__ = "0.2.0"
