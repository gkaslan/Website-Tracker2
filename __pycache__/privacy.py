from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from sitetools import _check, _empty, _score, fetch_html
from safety import UnsafeURL
from main import normalize_url

import requests

# host (or parent domain) -> (name, kind)
TRACKERS = {
    "google-analytics.com": ("Google Analytics", "Analytics"),
    "googletagmanager.com": ("Google Tag Manager", "Analytics"),
    "doubleclick.net": ("Google Ads (DoubleClick)", "Advertising"),
    "googlesyndication.com": ("Google AdSense", "Advertising"),
    "googleadservices.com": ("Google Ads", "Advertising"),
    "connect.facebook.net": ("Meta Pixel", "Advertising"),
    "hotjar.com": ("Hotjar", "Session recording"),
    "clarity.ms": ("Microsoft Clarity", "Session recording"),
    "segment.com": ("Segment", "Analytics"),
    "segment.io": ("Segment", "Analytics"),
    "mixpanel.com": ("Mixpanel", "Analytics"),
    "amplitude.com": ("Amplitude", "Analytics"),
    "analytics.tiktok.com": ("TikTok Pixel", "Advertising"),
    "ads-twitter.com": ("X (Twitter) Ads", "Advertising"),
    "snap.licdn.com": ("LinkedIn Insight Tag", "Advertising"),
    "criteo.com": ("Criteo", "Advertising"),
    "taboola.com": ("Taboola", "Advertising"),
    "outbrain.com": ("Outbrain", "Advertising"),
    "hs-scripts.com": ("HubSpot", "Marketing"),
    "intercom.io": ("Intercom", "Chat widget"),
    "static.cloudflareinsights.com": ("Cloudflare Web Analytics", "Analytics (no cookies)"),
    "plausible.io": ("Plausible", "Analytics (privacy-friendly)"),
}

SECOND_LEVEL = {"co", "com", "org", "net", "gov", "edu", "ac"}


class ResourceParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.resources = []
        self.anchors = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in ("script", "img", "iframe", "source", "embed", "video", "audio") and a.get("src"):
            self.resources.append(a["src"])
        elif tag == "link" and a.get("href"):
            rel = a.get("rel", "").lower()
            if any(word in rel for word in ("stylesheet", "preload", "icon")):
                self.resources.append(a["href"])
        elif tag == "a" and a.get("href"):
            self.anchors.append(a["href"])


def base_domain(host):
    """Rough registrable domain (without a full public suffix list)."""
    labels = host.lower().split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def identify_tracker(host):
    for key, info in TRACKERS.items():
        if host == key or host.endswith("." + key):
            return info
    return None


def read_cookies(response):
    try:
        raw = response.raw.headers.getlist("Set-Cookie")
    except Exception:
        raw = []
    cookies = []
    for text in raw:
        parts = [p.strip() for p in text.split(";")]
        flags = [p.lower() for p in parts[1:]]
        samesite = next((p.split("=", 1)[1] for p in flags if p.startswith("samesite=")), "")
        cookies.append({
            "name": parts[0].split("=")[0],
            "secure": "secure" in flags,
            "httponly": "httponly" in flags,
            "samesite": samesite,
        })
    return cookies


def privacy_check(url, page=None):
    url = normalize_url(url)
    result = _empty()
    try:
        response, html = page or fetch_html(url)
    except (requests.exceptions.RequestException, UnsafeURL) as e:
        result["error"] = f"Could not load the page: {e}"
        return result

    final_url = response.url
    site_host = urlparse(final_url).hostname or ""
    site_base = base_domain(site_host)
    is_https = final_url.startswith("https://")

    parser = ResourceParser()
    parser.feed(html)

    third_party = {}
    mixed = 0
    for src in parser.resources:
        full = urljoin(final_url, src)
        parsed = urlparse(full)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            continue
        if is_https and parsed.scheme == "http":
            mixed += 1
        if base_domain(parsed.hostname) != site_base:
            third_party[parsed.hostname] = third_party.get(parsed.hostname, 0) + 1

    trackers = {}
    rows = []
    for host, count in sorted(third_party.items(), key=lambda item: -item[1])[:25]:
        info = identify_tracker(host)
        if info:
            trackers[info[0]] = info[1]
            label = f"Tracker: {info[0]} ({info[1]})"
        else:
            label = "Other third party"
        rows.append([host, label, str(count)])
    for host in third_party:  # trackers beyond the 25 shown rows
        info = identify_tracker(host)
        if info:
            trackers[info[0]] = info[1]

    cookies = read_cookies(response)
    checks = result["checks"]

    n = len(third_party)
    checks.append(_check("Third-party hosts", str(n),
                         "good" if n <= 3 else "warn" if n <= 10 else "bad",
                         "Every outside host that loads on the page can see the visitor's IP address."))
    names = sorted(trackers)
    checks.append(_check("Known trackers", ", ".join(names) if names else "none",
                         "good" if not names else "warn" if len(names) <= 2 else "bad",
                         "Trackers can follow visitors across different sites."))
    if is_https:
        checks.append(_check("Mixed content", str(mixed), "good" if mixed == 0 else "bad",
                             "Some resources load over plain http on an https page."))
    else:
        checks.append(_check("HTTPS", "no", "bad", "The connection is not encrypted."))

    if not cookies:
        checks.append(_check("Cookies set on first load", "none", "good"))
    else:
        insecure = [c for c in cookies if not c["secure"]]
        if is_https and insecure:
            checks.append(_check("Cookies set on first load",
                                 f"{len(cookies)} ({len(insecure)} without Secure)", "warn",
                                 "Cookies on https sites should have the Secure flag."))
        else:
            checks.append(_check("Cookies set on first load", str(len(cookies)), "good"))

    has_referrer = "Referrer-Policy" in response.headers
    checks.append(_check("Referrer-Policy header", "present" if has_referrer else "missing",
                         "good" if has_referrer else "warn",
                         "Controls how much of the page address is sent to other sites."))

    words = ("privacy", "gizlilik", "kvkk", "datenschutz")
    has_policy = any(any(w in href.lower() for w in words) for href in parser.anchors)
    checks.append(_check("Privacy policy link", "found" if has_policy else "not found",
                         "good" if has_policy else "warn",
                         "No link containing 'privacy' was found on this page."))

    result["score"] = _score(checks)
    result["headline"] = f"Privacy score: {result['score']}/100"
    result["tables"] = [
        {"title": "Third-party hosts",
         "headers": ["Host", "Type", "Resources"], "rows": rows},
        {"title": "Cookies set on first load",
         "headers": ["Name", "Secure", "HttpOnly", "SameSite"],
         "rows": [[c["name"], "yes" if c["secure"] else "no",
                   "yes" if c["httponly"] else "no", c["samesite"] or "-"] for c in cookies]},
    ]
    result["note"] = ("Based on the first page only. Trackers that other scripts load later are not "
                      "seen, and the tracker list is small. This is a rough picture, not legal advice.")
    return result
