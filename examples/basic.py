"""Route curl_cffi through ProxyHat residential proxies with a browser fingerprint.

Set PROXYHAT_API_KEY (or PROXYHAT_USERNAME + PROXYHAT_PASSWORD) first:

    export PROXYHAT_API_KEY=ph_your_api_key
    python examples/basic.py
"""

import curl_cffi

from curl_cffi_proxyhat import ProxyHatSession, proxyhat_proxies

# 1) A session: sticky US residential IP for every request, Chrome TLS fingerprint.
with ProxyHatSession(country="us", impersonate="chrome") as session:
    resp = session.get("https://tls.browserleaks.com/json")
    print("session exit:", resp.json().get("ip"))

# 2) Rotating: a fresh residential IP on every request.
with ProxyHatSession(country="us", sticky=False) as rotating:
    for _ in range(3):
        print("rotating exit:", rotating.get("https://api.ipify.org").text)

# 3) Just the proxy dict, for a bare curl_cffi call.
proxies = proxyhat_proxies(country="de", sticky="1h")
resp = curl_cffi.get("https://api.ipify.org", impersonate="chrome", proxies=proxies)
print("one-shot exit:", resp.text)
