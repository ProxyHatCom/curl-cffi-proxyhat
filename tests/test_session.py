"""Tests for ProxyHatSession.

A ProxyHatSession is a real ``curl_cffi.requests.Session`` subclass, so we
construct it for real (construction is offline — it never opens a connection)
and inspect the ``proxies`` / ``impersonate`` the base session stored. To prove
requests are routed without ever hitting the network we monkeypatch the base
``Session.request`` and assert our ``get()`` lands there instead of a socket.
"""

from types import SimpleNamespace

from curl_cffi.requests import Session

from curl_cffi_proxyhat import ProxyHatSession


def sub_user(**kw):
    base = dict(
        uuid="u",
        name=None,
        proxy_username="good",
        proxy_password="secret",
        traffic_limit=0,
        used_traffic=0,
        suspended_at=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


class TestSessionProxies:
    def test_is_a_curl_cffi_session(self):
        with ProxyHatSession(username="ph-1", password="pw") as s:
            assert isinstance(s, Session)

    def test_proxies_carry_geo_and_sticky(self):
        with ProxyHatSession(username="ph-1", password="pw", country="us") as s:
            url = s.proxies["https"]
            assert url.startswith("http://ph-1-country-us")
            assert "@gate.proxyhat.com:8080" in url
            # Sticky by default: pinned IP for the whole session.
            assert "-sid-" in url
            assert "-ttl-30m" in url

    def test_rotating_when_sticky_false(self):
        with ProxyHatSession(username="ph-1", password="pw", sticky=False) as s:
            url = s.proxies["https"]
            assert "-sid-" not in url
            assert "-ttl-" not in url

    def test_socks5_and_full_geo(self):
        with ProxyHatSession(
            username="ph-1",
            password="pw",
            protocol="socks5",
            country="de",
            region="berlin",
            city="berlin",
            filter="high",
            sticky="1h",
        ) as s:
            url = s.proxies["http"]
            assert url.startswith("socks5h://ph-1-country-de")
            assert "-region-berlin" in url and "-city-berlin" in url
            assert "-filter-high" in url and "-ttl-1h" in url
            assert "@gate.proxyhat.com:1080" in url


class TestImpersonate:
    def test_default_impersonate_is_chrome(self):
        with ProxyHatSession(username="ph-1", password="pw") as s:
            assert s.impersonate == "chrome"

    def test_impersonate_passthrough(self):
        with ProxyHatSession(username="ph-1", password="pw", impersonate="safari17_0") as s:
            assert s.impersonate == "safari17_0"

    def test_impersonate_none_allowed(self):
        with ProxyHatSession(username="ph-1", password="pw", impersonate=None) as s:
            assert s.impersonate is None


class TestForwarding:
    def test_extra_kwargs_forwarded_to_base_session(self):
        with ProxyHatSession(username="ph-1", password="pw", timeout=12, verify=False) as s:
            assert s.timeout == 12
            assert s.verify is False

    def test_get_routes_through_base_request_no_network(self, monkeypatch):
        captured = {}

        def fake_request(self, method, url, *args, **kwargs):
            captured["method"] = method
            captured["url"] = url
            captured["proxies"] = self.proxies
            captured["impersonate"] = self.impersonate
            return SimpleNamespace(status_code=200)

        # Patch the inherited base method so no socket is ever opened.
        monkeypatch.setattr(Session, "request", fake_request)
        with ProxyHatSession(username="ph-1", password="pw", country="us") as s:
            resp = s.get("https://example.com")
        assert resp.status_code == 200
        assert captured["method"] == "GET"
        assert captured["url"] == "https://example.com"
        assert captured["proxies"]["https"].startswith("http://ph-1-country-us")
        assert captured["impersonate"] == "chrome"


class TestApiKeyResolution:
    def test_api_key_builds_session_proxies(self, monkeypatch):
        users = [sub_user(proxy_username="good", proxy_password="secret")]
        fake_client = SimpleNamespace(sub_users=SimpleNamespace(list=lambda: users))
        monkeypatch.setattr("curl_cffi_proxyhat._resolve.ProxyHat", lambda **kw: fake_client)
        with ProxyHatSession(api_key="ph_key", country="us", sticky=False) as s:
            assert s.proxies["http"].startswith("http://good-country-us:secret@gate.proxyhat.com:8080")
