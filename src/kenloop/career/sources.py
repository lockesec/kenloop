"""Job boards. Each adapter returns a FetchResult whose status says what
happened: ``ok`` (the board listed postings; a keyword filter may keep none of them),
``empty`` (the board answered with no postings at all) or
``error`` (it did not answer). An error is never an empty board, and an empty
board is never evidence that a posting closed.

Adapters: the public posting APIs of Greenhouse, Lever and Ashby, Workday's job-site search,
an iCIMS career site's own search page (HTML; postings read from their schema.org JobPosting)
(``cxs``; ranked by relevance and paged, so a Workday listing can be PARTIAL: ``complete`` says so,
and a partial listing is never read as a posting closing), plus
``fixture`` (a local JSON file, ``HOME/fixtures/<org>.json``, for tests,
demos and boards you copy by hand). Postings are normalised to
``{board, org, ext_id, title, location, url, jd}``, plus ``posted`` (the ISO date the board
says the posting went up) where the board states one; a fixture may add ``deadline`` and
``posted``.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from .. import __version__
from ..core import home as H
from .ats import strip_html

USER_AGENT = f"{H.NAME}/{__version__}"
TIMEOUT = 20
MAX_BYTES = 20_000_000      # a board response larger than this is an error, not a board
MIN_INTERVAL = 1.0          # seconds between requests to one host
_last_hit: dict = {}

SENIOR_RE = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|director|manager|mgr|vp|vice president|chief|"
    r"head of|distinguished|architect|iii|iv)\b", re.IGNORECASE)


def is_senior(title: str) -> bool:
    """Senior, lead and management titles. "II" is mid-level and kept."""
    return bool(SENIOR_RE.search(title or ""))


@dataclass
class FetchResult:
    status: str                       # ok | empty | error
    postings: list = field(default_factory=list)
    error: str = ""
    total: int = 0                    # postings the board listed, before any keyword filter
    complete: bool = True             # False: the board listed only part of what it holds (Workday paging)


class UnsafeURL(ValueError):
    """A fetch refused before or during a redirect."""


def _host_is_public(host: str) -> bool:
    """Every address the name resolves to is a public one: not loopback, private, link-local, reserved,
    multicast or unspecified (a board redirected to 127.0.0.1 was fetched)."""
    import ipaddress
    import socket
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        inner = getattr(ip, "ipv4_mapped", None) or getattr(ip, "sixtofour", None) or ip
        if ip.version == 6 and ip in ipaddress.ip_network("64:ff9b::/96"):      # NAT64 carries an IPv4
            inner = ipaddress.ip_address(int(ip) & 0xFFFFFFFF)
        if not (ip.is_global and inner.is_global) or ip.is_multicast or inner.is_multicast:
            return False              # not global: also carrier-grade NAT (100.64/10, tailnets) and NAT64
    return bool(infos)


def check_url(url: str, host: str | None = None) -> None:
    """Raise UnsafeURL unless `url` is https, on `host` when given (a redirect stays on its board), and
    its host resolves to public addresses only."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or not u.hostname:
        raise UnsafeURL(f"{url[:120]}: only https URLs are fetched")
    if host is not None and u.hostname.lower() != host.lower():
        raise UnsafeURL(f"redirect from {host} to {u.hostname} refused: a board's answer stays on its host")
    if u.username or u.password:
        raise UnsafeURL(f"{url[:120]}: credentials in a URL are refused")
    if not _host_is_public(u.hostname):
        raise UnsafeURL(f"{u.hostname}: resolves to a loopback, private or link-local address, or not at all")


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl, urllib.parse.urlsplit(req.full_url).hostname)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameHostRedirect)


def _open(req):
    """urlopen with the URL checked first and every redirect checked again (https, same host, public)."""
    check_url(req.full_url)
    return _OPENER.open(req, timeout=TIMEOUT)


def _get_json(url: str):
    host = urllib.parse.urlsplit(url).netloc
    wait = MIN_INTERVAL - (time.monotonic() - _last_hit.get(host, -1e9))
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with _open(req) as r:
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError(f"response larger than {MAX_BYTES} bytes")
    return json.loads(body.decode("utf-8"))


def _post_json(url: str, payload: dict):
    host = urllib.parse.urlsplit(url).netloc
    wait = MIN_INTERVAL - (time.monotonic() - _last_hit.get(host, -1e9))
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.monotonic()
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json",
                                          "Content-Type": "application/json"})
    with _open(req) as r:
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError(f"response larger than {MAX_BYTES} bytes")
    return json.loads(body.decode("utf-8"))


def iso_day(v) -> str | None:
    """A board's timestamp as an ISO date: '2026-10-20T14:03:00-04:00', '2026-10-20', or epoch
    milliseconds (Lever). Anything else is None: an unparsed date is not a date."""
    if isinstance(v, bool):
        return None
    import datetime as _dt
    if isinstance(v, (int, float)) and v > 0:
        try:                          # an epoch past year 9999 (or inf) is no date, not a crash
            return _dt.datetime.fromtimestamp(v / 1000, _dt.timezone.utc).date().isoformat()
        except (OverflowError, OSError, ValueError):
            return None
    m = re.match(r"\s*(\d{4}-\d{2}-\d{2})", str(v or ""))
    if not m:
        return None
    try:
        return _dt.date.fromisoformat(m.group(1)).isoformat()    # 2026-02-30 has the shape, not the day
    except ValueError:
        return None


_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]")


def clean_text(s):
    """Text with each lone surrogate (not encodable as UTF-8) and each terminal control character
    (ESC, BEL, C1 codes: the start of a screen-clearing or title-setting sequence) replaced by U+FFFD.
    Tab, newline and carriage return stay: they are layout."""
    if not isinstance(s, str):
        return s
    return _CONTROL.sub("\ufffd", s)


def _norm(board, org, ext_id, title, location, url, jd, **extra) -> dict:
    p = {"board": board, "org": org, "ext_id": "" if ext_id is None else str(ext_id),
         "title": title or "", "location": location or "", "url": url or "", "jd": jd or ""}
    p.update({k: v for k, v in extra.items() if v})
    p["sanitised"] = [k for k, v in p.items() if isinstance(v, str) and clean_text(v) != v]
    for k in p["sanitised"]:
        p[k] = clean_text(p[k])
    if not p["sanitised"]:
        del p["sanitised"]
    return p


_WORKPLACE = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite",
              "in-office": "onsite"}


def _workplace(v):
    return _WORKPLACE.get(str(v or "").strip().lower())


def _ashby_pay(j):
    for tier in ((j.get("compensation") or {}).get("compensationTiers") or []):
        for c in tier.get("components") or []:
            if c.get("compensationType") == "Salary" and isinstance(c.get("maxValue"), (int, float)):
                iv = str(c.get("interval") or "").upper()
                interval = "hour" if "HOUR" in iv else "year" if "YEAR" in iv else None
                if interval and c.get("currencyCode"):
                    lo = c.get("minValue") if isinstance(c.get("minValue"), (int, float)) else c["maxValue"]
                    return {"min": lo, "max": c["maxValue"], "currency": c["currencyCode"],
                            "interval": interval, "source": "board field"}
    return None


def _ashby_benefits(j):
    """Benefits the board states as fields: equity, from a compensation component."""
    for tier in ((j.get("compensation") or {}).get("compensationTiers") or []):
        for c in tier.get("components") or []:
            if "equity" in str(c.get("compensationType") or "").lower():
                return ["equity"]
    return None


def _lever_pay(j):
    r = j.get("salaryRange") or {}
    if isinstance(r.get("max"), (int, float)) and r.get("currency"):
        iv = str(r.get("interval") or "").lower()
        interval = "hour" if "hour" in iv else "year" if "year" in iv else None
        if interval:
            return {"min": r.get("min") if isinstance(r.get("min"), (int, float)) else r["max"],
                    "max": r["max"], "currency": r["currency"], "interval": interval,
                    "source": "board field"}
    return None


def _greenhouse(org):
    data = _get_json(f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(org)}/jobs?content=true")
    return [_norm("greenhouse", org, j.get("id"), j.get("title"), (j.get("location") or {}).get("name"),
                  j.get("absolute_url"), strip_html(html.unescape(j.get("content") or ""), structure=True),
                  posted=iso_day(j.get("first_published") or j.get("updated_at")))
            for j in data.get("jobs", [])]


def _lever_text(j) -> str:
    """A Lever posting's whole text: the description, then each of `lists` (where Lever keeps
    the requirements) as a `##` heading and its items, then the closing `additional` text."""
    parts = [j.get("descriptionPlain") or strip_html(j.get("description"), structure=True) or ""]
    for item in j.get("lists") or []:
        if isinstance(item, dict):
            head = clean_text(str(item.get("text") or "")).strip()
            body = strip_html(f"<ul>{item.get('content') or ''}</ul>", structure=True).strip()
            parts.append((f"## {head}\n" if head else "") + body)
    extra = j.get("additionalPlain") or strip_html(j.get("additional"), structure=True)
    if extra:
        parts.append(extra)
    return "\n\n".join(p for p in parts if p and p.strip())


def _lever(org):
    data = _get_json(f"https://api.lever.co/v0/postings/{urllib.parse.quote(org)}?mode=json")
    return [_norm("lever", org, j.get("id"), j.get("text"), (j.get("categories") or {}).get("location"),
                  j.get("hostedUrl"), _lever_text(j), workplace=_workplace(j.get("workplaceType")),
                  pay=_lever_pay(j), posted=iso_day(j.get("createdAt")))
            for j in data]


def _ashby(org):
    data = _get_json(f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(org)}"
                     "?includeCompensation=true")
    return [_norm("ashby", org, j.get("id"), j.get("title"), j.get("location"),
                  j.get("jobUrl") or j.get("applyUrl"),
                  j.get("descriptionPlain") or strip_html(j.get("descriptionHtml"), structure=True),
                  workplace=_workplace(j.get("workplaceType")), pay=_ashby_pay(j),
                  board_benefits=_ashby_benefits(j), posted=iso_day(j.get("publishedAt")))
            for j in data.get("jobs", [])]


def _fixture(org, cfg):
    p = cfg.home / "fixtures" / f"{org}.json"
    if not p.is_file():
        raise FileNotFoundError(f"no fixture board at {p}")
    if p.stat().st_size > MAX_BYTES:
        raise ValueError(f"{p} is larger than {MAX_BYTES} bytes")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{p} must hold a JSON list of postings")
    for n, j in enumerate(data, 1):
        _check_fixture_entry(p.name, n, j)
    return [_norm("fixture", org, j.get("ext_id"), j.get("title"), j.get("location"), j.get("url"),
                  strip_html(j.get("jd"), structure=True), deadline=j.get("deadline"),
                  workplace=_workplace(j.get("workplace")), posted=iso_day(j.get("posted"))) for j in data]


def _check_fixture_entry(name: str, n: int, j) -> None:
    """A fixture posting is an object with a non-empty text title; the other fields are text
    (ext_id may also be a number) or null. Anything else is named, never read as an empty field."""
    if not isinstance(j, dict):
        raise ValueError(f"{name}: entry {n} is not an object (a posting is {{\"title\": ..., ...}})")
    if not isinstance(j.get("title"), str) or not j["title"].strip():
        raise ValueError(f"{name}: entry {n} has no title (a non-empty text field)")
    for k in ("location", "url", "jd", "deadline", "workplace", "posted"):
        if j.get(k) is not None and not isinstance(j[k], str):
            raise ValueError(f"{name}: entry {n}: {k} must be text or null, not {type(j[k]).__name__}")
    if j.get("ext_id") is not None and (isinstance(j["ext_id"], bool) or not isinstance(j["ext_id"], (str, int))):
        raise ValueError(f"{name}: entry {n}: ext_id must be text or a whole number or null, "
                         f"not {type(j['ext_id']).__name__}")


WORKDAY_HOST = re.compile(r"^[a-z0-9-]{1,63}\.wd\d{1,3}\.myworkdayjobs\.com$")
WORKDAY_SITE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
WORKDAY_PAGE = 20
# postings read per search; past this the listing is partial and says so. Was 200: the 2026-11-12
# digest read crowdstrike 200 of 382, leidos 200 of 1659, bah 200 of 2000 matches, so every posting
# past the 10th page was never seen. Listing pages are cheap (one paced request per 20); the per-posting
# detail is read only for titles the caller's `detail_for` accepts (the digest passes the families).
WORKDAY_MAX = 2000


def _workday(org, target, keyword, detail_for=None):
    """Workday's own job-site search (the JSON the career site itself calls). It pages by
    relevance, so it is searched with the keyword server side and read up to WORKDAY_MAX; a
    listing cut short is returned as partial. Each posting's detail is read for its text, the
    date it went up and its full location; with `detail_for` (title -> bool) only the postings
    it accepts are (one request each, paced), the rest keep the listing's title and location."""
    host, site = (target or {}).get("host"), (target or {}).get("site")
    if not host or not site:
        raise ValueError(f"workday:{org} needs `host` and `site` in its [sources] target "
                         "(e.g. host = \"acme.wd1.myworkdayjobs.com\", site = \"External\")")
    cxs = f"https://{host}/wday/cxs/{urllib.parse.quote(org)}/{urllib.parse.quote(site)}"
    out, offset, total = [], 0, None
    while total is None or offset < min(total, WORKDAY_MAX):
        page = _post_json(f"{cxs}/jobs", {"appliedFacets": {}, "limit": WORKDAY_PAGE, "offset": offset,
                                          "searchText": keyword or ""})
        if not isinstance(page, dict):
            raise ValueError(f"workday:{org}: the search answered with {type(page).__name__}, not an object")
        if total is None:
            total = int(page.get("total") or 0)
        posts = page.get("jobPostings") or []
        if not posts:
            break
        for j in posts:
            ext = j.get("externalPath") or ""
            if ext and not _workday_path_ok(ext):
                continue              # a path that could leave the board's site is not followed or linked
            info = {}
            if ext and (detail_for is None or detail_for(j.get("title") or "")):
                detail = _get_json(f"{cxs}{ext}")
                info = (detail or {}).get("jobPostingInfo") or {} if isinstance(detail, dict) else {}
            out.append(_norm("workday", org, ext, j.get("title"), info.get("location") or j.get("locationsText"),
                             info.get("externalUrl") or f"https://{host}/{site}{ext}",
                             strip_html(info.get("jobDescription"), structure=True),
                             posted=iso_day(info.get("startDate"))))
        offset += WORKDAY_PAGE
    return out, (total or 0)


# /job/City/Title_R123: segments of unreserved characters and %-escapes, no //, ?, #, @. Linear: no
# nested quantifier (the first form backtracked exponentially on a long path that did not match).
_WORKDAY_PATH = re.compile(r"/[A-Za-z0-9._~%-]+(?:/[A-Za-z0-9._~%-]+)*/?")
_DOT_SEGMENT = re.compile(r"(?:^|/)\.\.?(?:/|$)")


def _workday_path_ok(ext) -> bool:
    """A Workday externalPath that stays a path on the board's site: the shape above, and once its
    %-escapes are decoded no dot segment (also `.%2e`), no encoded slash or backslash, and no second
    layer of escapes (`%252f`)."""
    if not isinstance(ext, str) or len(ext) > 500 or not _WORKDAY_PATH.fullmatch(ext):
        return False
    dec = urllib.parse.unquote(ext)
    return not (_DOT_SEGMENT.search(dec) or "\\" in dec or "%" in dec or dec.count("/") != ext.count("/"))


ICIMS_HOST = re.compile(r"^[a-z0-9-]{1,63}\.icims\.com$")
ICIMS_MAX_PAGES = 50        # search pages read per keyword (20 postings each); past this the listing is partial
_ICIMS_ANCHOR = re.compile(r"<a\s[^>]*\bhref=\"(?P<url>https://(?P<host>[a-z0-9.-]+)/jobs/(?P<id>\d+)/[^\"]*)\"[^>]*>",
                           re.IGNORECASE)
_ICIMS_TITLE_ATTR = re.compile(r"\btitle=\"\d+\s*-\s*(?P<t>[^\"]*)\"", re.IGNORECASE)
_ICIMS_PAGES = re.compile(r"Page\s+(\d+)\s+of\s+(\d+)", re.IGNORECASE)
_LD_JSON = re.compile(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)


def _get_text(url: str) -> str:
    """A page's HTML, paced per host like the JSON reads."""
    host = urllib.parse.urlsplit(url).netloc
    wait = MIN_INTERVAL - (time.monotonic() - _last_hit.get(host, -1e9))
    if wait > 0:
        time.sleep(wait)
    _last_hit[host] = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with _open(req) as r:
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError(f"response larger than {MAX_BYTES} bytes")
    return body.decode("utf-8", "replace")


def _drop_query(url: str, key: str) -> str:
    """The url without `key` in its query, the other parameters kept ('?in_iframe=1&a=b' -> '?a=b')."""
    u = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if k != key]
    return urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q)))


def _with_query(url: str, key: str, value: str) -> str:
    u = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True) if k != key] + [(key, value)]
    return urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q)))


def icims_listing(page: str, host: str) -> tuple:
    """([(job id, url, title)], (page, of pages) or None) from one iCIMS search page. Only links to
    this board's own /jobs/<id>/ pages count; the title is the anchor's 'ID - Title' attribute, else
    its <h3>."""
    out, seen = [], set()
    for m in _ICIMS_ANCHOR.finditer(page or ""):
        if m.group("host").lower() != host or m.group("id") in seen:
            continue
        te = re.compile(r"</a\s*>", re.I).search(page, m.end())     # </A> closes an anchor too
        tag_end = te.start() if te else -1
        tm = _ICIMS_TITLE_ATTR.search(m.group(0))
        title = tm.group("t") if tm else re.sub(r"<[^>]+>", " ", page[m.end():tag_end if tag_end > 0 else m.end()])
        title = re.sub(r"\s+", " ", html.unescape(title)).replace("Job Title", "").strip()
        if not title:
            continue
        seen.add(m.group("id"))
        out.append((m.group("id"), _drop_query(html.unescape(m.group("url")), "in_iframe"), title))
    pg = _ICIMS_PAGES.search(page or "")
    return out, ((int(pg.group(1)), int(pg.group(2))) if pg else None)


def job_posting_ld(page: str) -> dict:
    """The schema.org JobPosting a posting page embeds ({} when it has none)."""
    for block in _LD_JSON.findall(page or ""):
        try:
            d = json.loads(block)
        except ValueError:
            continue
        for item in (d if isinstance(d, list) else [d]):
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return {}


def _ld_location(ld: dict) -> str:
    places = ld.get("jobLocation") or []
    parts = []
    for pl in (places if isinstance(places, list) else [places]):
        a = (pl or {}).get("address") or {} if isinstance(pl, dict) else {}
        bits = [str(a.get(k)) for k in ("addressLocality", "addressRegion", "addressCountry")
                if a.get(k) and str(a.get(k)).upper() != "UNAVAILABLE"]
        if bits:
            parts.append(", ".join(bits))
    if str(ld.get("jobLocationType") or "").upper() == "TELECOMMUTE":
        parts.insert(0, "Remote")
    return "; ".join(dict.fromkeys(parts))


def _icims(org, target, keyword, detail_for=None):
    """An iCIMS career site's own search page (HTML; iCIMS has no public posting API). Searched with
    the keyword server side and read page by page to its 'Page X of Y'; a listing cut at
    ICIMS_MAX_PAGES is partial. Each posting's page embeds a schema.org JobPosting (title, date posted,
    location, description), read only for titles `detail_for` accepts, like Workday. Found in use
    (2026-11-11): an application on an iCIMS board was found by hand, too late, because nothing watched it."""
    host = (target or {}).get("host")
    if not host or not ICIMS_HOST.match(host):
        raise ValueError(f"icims:{org} needs `host` in its [sources] target (e.g. host = \"careers-acme.icims.com\")")
    base = f"https://{host}/jobs/search?ss=1&in_iframe=1&searchKeyword={urllib.parse.quote(keyword or '')}"
    out, n, pages = [], 0, None
    while n < ICIMS_MAX_PAGES and (pages is None or n < pages):
        listing, pg = icims_listing(_get_text(f"{base}&pr={n}"), host)
        if pages is None:
            pages = pg[1] if pg else 1
        if not listing:
            break
        for job_id, url, title in listing:
            ld = {}
            if detail_for is None or detail_for(title):
                ld = job_posting_ld(_get_text(_with_query(url, "in_iframe", "1")))
            out.append(_norm("icims", org, job_id, ld.get("title") or title, _ld_location(ld), url,
                             strip_html(ld.get("description"), structure=True),
                             posted=iso_day(ld.get("datePosted"))))
        n += 1
    complete = pages is not None and n >= pages
    return out, complete


BOARDS = {"greenhouse": _greenhouse, "lever": _lever, "ashby": _ashby, "workday": _workday,
          "icims": _icims, "fixture": _fixture}


def fetch(board: str, org: str, cfg, keyword: str | None = None, target: dict | None = None,
          detail_for=None) -> FetchResult:
    fn = BOARDS.get(board)
    if not isinstance(org, str) or not H.SAFE_NAME.match(org or "") or ".." in org:
        return FetchResult("error", error=f"org {org!r} is not a safe name (a-z, 0-9, '.', '-', '_')")
    if fn is None:
        return FetchResult("error", error=f"unknown board {board!r} (known: {', '.join(BOARDS)})")
    if target is None:
        target = next((t for t in getattr(cfg, "targets", []) if t.get("board") == board and t.get("org") == org), None)
    try:
        if board == "workday":
            # searched server side: the listing is what matched, and it is partial when the
            # board holds more matches than were read
            postings, matched = fn(org, target, keyword, detail_for)
            if not postings:
                return FetchResult("empty") if not matched else FetchResult(
                    "error", error=f"workday:{org}: the search counted {matched} but listed none")
            return FetchResult("ok", postings, total=matched, complete=len(postings) >= matched)
        if board == "icims":
            # searched server side too; iCIMS states pages, not a count, so `complete` comes from them
            postings, complete = fn(org, target, keyword, detail_for)
            if not postings:
                return FetchResult("empty")
            return FetchResult("ok", postings, total=len(postings), complete=complete)
        postings = fn(org, cfg) if board == "fixture" else fn(org)
    except (urllib.error.URLError, OSError, ValueError, AttributeError, TypeError, UnicodeDecodeError) as e:
        return FetchResult("error", error=f"{board}:{org}: {e}")
    total = len(postings)
    if not total:
        return FetchResult("empty")                  # the board itself listed nothing
    if keyword:
        postings = [p for p in postings if keyword.lower() in p["title"].lower()]
    return FetchResult("ok", postings, total=total)  # a keyword that matches none is still "ok"
