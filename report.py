from datetime import datetime

import requests

from analyze import analyze_url
from main import check_url, normalize_url
from popularity import popularity
from privacy import privacy_check
from safety import UnsafeURL
from sitetools import _empty, detect_tech, fetch_html, seo_check, trace_redirects


def performance_tool(url):
    """Performance analysis in the same shape the other tools use."""
    a = analyze_url(url)
    r = _empty()
    if a["error"]:
        r["error"] = a["error"]
        return r
    timings = [t for t in a["timings"] if t["ms"] is not None]
    biggest = max((t["ms"] for t in timings), default=0) or 1
    r["headline"] = f"Performance score: {a['score']}/100"
    r["score"] = a["score"]
    r["bars"] = [{"label": t["label"], "ms": t["ms"],
                  "pct": max(2, round(100 * t["ms"] / biggest))} for t in timings]
    r["checks"] = a["checks"]
    r["table"] = {"title": "Details", "headers": ["Item", "Value"],
                  "rows": [list(item) for item in a["info"]]}
    r["note"] = ("DNS, TCP and TLS are measured on a separate connection. TTFB and total time "
                 "come from the page request itself.")
    return r


def _health_section(h):
    r = _empty()
    r["headline"] = h["status"]
    r["cards"] = [("Status", h["status"]),
                  ("Status code", str(h["code"]) if h["code"] != "" else "-"),
                  ("Response time", f"{h['ms']} ms" if h["ms"] != "" else "-")]
    r["note"] = h["explanation"]
    return r


def _safe(func, *args):
    try:
        return func(*args)
    except Exception as e:  # one broken check should not break the whole report
        r = _empty()
        r["error"] = f"This check failed: {e}"
        return r


def build_report(url):
    url = normalize_url(url)
    report = {"url": url, "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
              "sections": [], "summary": [], "notice": "", "error": ""}

    health = check_url(url)
    if health["status"] == "REFUSED":
        report["error"] = health["explanation"]
        return report

    sections = [("health", "Health", _health_section(health))]
    if health["code"] == "":
        report["notice"] = "The site could not be reached, so the other checks were skipped."
    else:
        try:
            page = fetch_html(url)
        except (requests.exceptions.RequestException, UnsafeURL):
            page = None
        sections += [
            ("performance", "Performance", _safe(performance_tool, url)),
            ("seo", "SEO", _safe(seo_check, url, page)),
            ("privacy", "Privacy", _safe(privacy_check, url, page)),
            ("tech", "Tech", _safe(detect_tech, url, page)),
            ("redirects", "Redirects", _safe(trace_redirects, url)),
            ("popularity", "Popularity", _safe(popularity, url)),
        ]

    for key, title, r in sections:
        report["sections"].append({"id": key, "title": title, "r": r})
        report["summary"].append((title, r["error"] or r["headline"] or "-", key))
    return report