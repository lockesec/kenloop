"""What the three board fetchers do around the request: the per-host pacing, the size cap and its
error, the decode, and the request each sends. Written before they share one body, so the merge has
to keep every one of these for every fetcher, and a later hardening of one is a hardening of all."""
import io
import json

import pytest

from kenloop.career import sources as S


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Clock:
    def __init__(self):
        self.now = 1000.0
        self.slept = []

    def monotonic(self):
        return self.now

    def sleep(self, s):
        self.slept.append(round(s, 6))
        self.now += s


@pytest.fixture
def net(monkeypatch):
    """A patched opener and clock: every request is recorded, every answer comes from `net.body`."""
    clock = _Clock()
    sent = []

    class Net:
        body = b"{}"

    def fake_open(req):
        sent.append(req)
        return _Resp(Net.body)

    monkeypatch.setattr(S, "_open", fake_open)
    monkeypatch.setattr(S.time, "monotonic", clock.monotonic)
    monkeypatch.setattr(S.time, "sleep", clock.sleep)
    monkeypatch.setattr(S, "_last_hit", {})
    Net.clock, Net.sent = clock, sent
    return Net


FETCHERS = {
    "get_json": lambda url: S._get_json(url),
    "post_json": lambda url: S._post_json(url, {"q": "x"}),
    "get_text": lambda url: S._get_text(url),
}


@pytest.mark.parametrize("name", FETCHERS)
def test_a_second_hit_on_one_host_waits_out_the_interval_and_another_host_does_not(net, name):
    f = FETCHERS[name]
    f("https://a.example/1")
    assert net.clock.slept == []
    net.clock.now += 0.25
    f("https://a.example/2")
    assert net.clock.slept == [round(S.MIN_INTERVAL - 0.25, 6)]
    f("https://b.example/1")
    assert len(net.clock.slept) == 1
    assert S._last_hit == {"a.example": net.clock.now, "b.example": net.clock.now}


@pytest.mark.parametrize("name", FETCHERS)
def test_a_body_one_byte_over_the_cap_is_an_error_and_at_the_cap_is_read(net, name, monkeypatch):
    monkeypatch.setattr(S, "MAX_BYTES", 8)
    net.body = b'"abcdef"'  # 8 bytes
    FETCHERS[name]("https://a.example/")
    net.body = b'"abcdefg"'
    with pytest.raises(ValueError) as e:
        FETCHERS[name]("https://a.example/")
    assert str(e.value) == "response larger than 8 bytes"


def test_json_fetchers_decode_strict_utf8_and_the_text_fetcher_replaces(net):
    net.body = b'"\xff"'
    for name in ("get_json", "post_json"):
        with pytest.raises(UnicodeDecodeError):
            FETCHERS[name]("https://a.example/")
    assert S._get_text("https://a.example/") == '"�"'
    net.body = json.dumps({"k": [1, "é"]}).encode()
    assert S._get_json("https://a.example/") == {"k": [1, "é"]}
    assert S._post_json("https://a.example/", {}) == {"k": [1, "é"]}


def test_each_fetcher_sends_its_own_method_headers_and_body(net):
    for f in FETCHERS.values():
        f("https://a.example/p?q=1")
    got = [(r.get_method(), r.full_url, sorted(r.header_items()), r.data) for r in net.sent]
    ua = ("User-agent", S.USER_AGENT)
    assert got == [
        ("GET", "https://a.example/p?q=1", [("Accept", "application/json"), ua], None),
        ("POST", "https://a.example/p?q=1",
         [("Accept", "application/json"), ("Content-type", "application/json"), ua], b'{"q": "x"}'),
        ("GET", "https://a.example/p?q=1", [("Accept", "text/html"), ua], None),
    ]


# --- board fetch safety: redirects, hosts, workday paths and addresses -------------------------------

def test_a_redirect_to_loopback_is_refused_and_plain_http_is_never_fetched(monkeypatch):
    """A 302 from a board to http://localhost/secret was followed and read."""
    import http.server
    import threading
    import urllib.request

    import pytest
    from kenloop.career import sources as S

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/board":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/secret")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"secret": true}')

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        port = srv.server_port
        with pytest.raises(S.UnsafeURL, match="only https"):
            S._get_json(f"http://127.0.0.1:{port}/board")
        with pytest.raises(S.UnsafeURL, match="loopback"):
            S.check_url(f"https://127.0.0.1:{port}/board")
        # the redirect check itself, with the first hop allowed: the Location is refused
        monkeypatch.setattr(S, "check_url", lambda url, host=None: None if host is None else
                            (_ for _ in ()).throw(S.UnsafeURL("redirect refused")))
        req = urllib.request.Request(f"http://127.0.0.1:{port}/board")
        with pytest.raises(S.UnsafeURL, match="redirect refused"):
            S._open(req)
    finally:
        srv.shutdown()


def test_check_url_refuses_another_host_and_credentials(monkeypatch):
    import pytest
    from kenloop.career import sources as S
    monkeypatch.setattr(S, "_host_is_public", lambda h: True)
    S.check_url("https://boards.example.com/a", "boards.example.com")
    with pytest.raises(S.UnsafeURL, match="refused"):
        S.check_url("https://elsewhere.example.com/a", "boards.example.com")
    with pytest.raises(S.UnsafeURL, match="credentials"):
        S.check_url("https://u:p@boards.example.com/a")


def test_a_workday_path_that_could_leave_the_site_is_not_followed(monkeypatch):
    from kenloop.career import sources as S
    calls = []

    def post(url, payload):
        return {"total": 3, "jobPostings": [{"title": "A", "externalPath": "/job/Denver/A_R1"},
                                            {"title": "B", "externalPath": "//evil.example/x"},
                                            {"title": "C", "externalPath": "/job/../../admin"}]} \
            if payload.get("offset", 0) == 0 else {"jobPostings": []}

    def get(url):
        calls.append(url)
        return {"jobPostingInfo": {"jobDescription": "x"}}
    monkeypatch.setattr(S, "_post_json", post)
    monkeypatch.setattr(S, "_get_json", get)
    got, _total = S._workday("acme", {"host": "acme.wd1.myworkdayjobs.com", "site": "External"}, "")
    titles = [p["title"] for p in got]
    assert titles == ["A"] and all("evil" not in c and ".." not in c for c in calls)


def test_the_workday_path_check_is_linear_and_reads_decoded_dot_segments():
    import time
    from kenloop.career import sources as S
    t = time.monotonic()
    assert not S._workday_path_ok("/" + "a" * 5000 + "!")                   # was exponential: hung the fetch
    assert time.monotonic() - t < 0.5
    for bad in ("/job/.%2e/admin", "/job/%2e./x", "/job/a%5cb", "/job/a%252fb", "/job/a%2fb", "//e/x", "/job/../x"):
        assert not S._workday_path_ok(bad), bad
    assert S._workday_path_ok("/job/Denver/Sr-Eng%20II_R9")


def test_non_global_addresses_are_not_public(monkeypatch):
    import socket
    from kenloop.career import sources as S
    for addr, ok in (("100.64.0.1", False),  # publish-gate: allow=private-ip
                     ("64:ff9b::7f00:1", False),  # publish-gate: allow=private-ip
                     ("::ffff:127.0.0.1", False),  # publish-gate: allow=private-ip
                     ("8.8.8.8", True)):
        fam = socket.AF_INET6 if ":" in addr else socket.AF_INET
        monkeypatch.setattr(socket, "getaddrinfo", lambda *a, _x=addr, _f=fam, **k: [(_f, 1, 6, "", (_x, 443))])
        assert S._host_is_public("board.example") is ok, addr

