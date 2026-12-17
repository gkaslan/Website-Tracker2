import csv
import os
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

from flask import Flask, Response, render_template_string, request
from werkzeug.middleware.proxy_fix import ProxyFix

from charts import line_chart
from main import (RESULTS_FILE, STATUS_EXPLANATIONS, STATUS_ORDER, check_url,
                  normalize_url, save_results)
from popularity import popularity
from privacy import privacy_check
from report import build_report, performance_tool
from sitetools import detect_tech, seo_check, trace_redirects

app = Flask(__name__)

# When hosted behind a proxy (Render, Nest, ...), set TRUST_PROXY=1 so the real
# visitor address is used for rate limiting.
if os.environ.get("TRUST_PROXY") == "1":
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

MAX_URLS = 5
RATE_LIMIT = 15   # POST requests allowed per visitor...
RATE_WINDOW = 60  # ...per this many seconds
_hits = defaultdict(deque)


@app.before_request
def rate_limit():
    if request.method != "POST":
        return None
    now = time.time()
    if len(_hits) > 5000:
        _hits.clear()
    queue = _hits[request.remote_addr]
    while queue and now - queue[0] > RATE_WINDOW:
        queue.popleft()
    if len(queue) >= RATE_LIMIT:
        return "Too many requests. Please wait a minute and try again.", 429
    queue.append(now)
    return None


# ------------------------------------------------------------------ look and feel

LIGHT = """
  --bg:#f4f5f7; --card:#ffffff; --text:#1c1e21; --muted:#606770; --border:#e4e6eb;
  --input-bg:#ffffff; --input-border:#ccd0d5; --link:#2563eb; --btn:#2563eb; --btn-hover:#1d4ed8;
  --tile:#f1f3f5; --error:#b91c1c; --shadow:rgba(0,0,0,.1);
  --chart-line:#2563eb; --chart-grid:#e4e6eb; --bar:#2563eb;
  --good-bg:#dcfce7; --good-fg:#166534; --warn-bg:#fef3c7; --warn-fg:#92400e;
  --bad-bg:#fee2e2; --bad-fg:#991b1b; --info-bg:#dbeafe; --info-fg:#1e40af;
  --neutral-bg:#e5e7eb; --neutral-fg:#374151;
"""

DARK = """
  --bg:#0f172a; --card:#1e293b; --text:#e2e8f0; --muted:#94a3b8; --border:#334155;
  --input-bg:#0f172a; --input-border:#475569; --link:#60a5fa; --btn:#2563eb; --btn-hover:#3b82f6;
  --tile:#0f172a; --error:#f87171; --shadow:rgba(0,0,0,.4);
  --chart-line:#60a5fa; --chart-grid:#334155; --bar:#60a5fa;
  --good-bg:#14532d; --good-fg:#86efac; --warn-bg:#78350f; --warn-fg:#fcd34d;
  --bad-bg:#7f1d1d; --bad-fg:#fca5a5; --info-bg:#1e3a8a; --info-fg:#93c5fd;
  --neutral-bg:#334155; --neutral-fg:#e2e8f0;
"""

BASE_CSS = """
* { box-sizing: border-box; }
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; background: var(--bg);
       color: var(--text); margin: 0; padding: 2rem 1rem; }
.box { max-width: 820px; margin: 0 auto; background: var(--card); padding: 1.5rem;
       border-radius: 12px; box-shadow: 0 1px 4px var(--shadow); }
h1 { margin-top: 0; font-size: 1.5rem; }
h2 { font-size: 1.15rem; margin-top: 1.8rem; word-break: break-word; }
.headline { font-size: 1.1rem; font-weight: 600; margin: 1rem 0 .25rem; word-break: break-word; }
textarea, input[type=text], select { width: 100%; padding: .6rem; font-size: 1rem;
       color: var(--text); background: var(--input-bg); border: 1px solid var(--input-border);
       border-radius: 8px; }
textarea { min-height: 110px; }
select { width: auto; max-width: 100%; }
button { margin-top: .75rem; padding: .6rem 1.2rem; font-size: 1rem; border: 0;
         border-radius: 8px; background: var(--btn); color: #fff; cursor: pointer; }
button:hover { background: var(--btn-hover); }
button.secondary { background: var(--neutral-bg); color: var(--neutral-fg); }
button.secondary:hover { background: var(--border); }
a { color: var(--link); }
.nav { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
       gap: .5rem 1rem; margin: 0 0 1.2rem; }
.nav .links { display: flex; flex-wrap: wrap; gap: .2rem .9rem; }
.theme-btn { margin: 0; padding: .3rem .8rem; font-size: .85rem;
             background: var(--neutral-bg); color: var(--neutral-fg); }
.theme-btn:hover { background: var(--border); }
.actions { display: flex; flex-wrap: wrap; gap: .6rem; margin: 1rem 0; }
.actions button { margin: 0; }
.hint { color: var(--muted); font-size: .9rem; }
.error { color: var(--error); }
table { width: 100%; border-collapse: collapse; margin-top: .75rem; }
th, td { text-align: left; padding: .5rem; border-bottom: 1px solid var(--border);
         vertical-align: top; font-size: .95rem; word-break: break-word; }
.badge { padding: .15rem .5rem; border-radius: 6px; font-weight: 600; font-size: .85rem;
         display: inline-block; }
.UP, .good { background: var(--good-bg); color: var(--good-fg); }
.REDIRECT { background: var(--info-bg); color: var(--info-fg); }
.BLOCKED, .warn { background: var(--warn-bg); color: var(--warn-fg); }
.DOWN, .bad { background: var(--bad-bg); color: var(--bad-fg); }
.REFUSED { background: var(--neutral-bg); color: var(--neutral-fg); }
.legend { margin-top: 1.25rem; font-size: .9rem; color: var(--muted); }
.legend div { margin: .2rem 0; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
        gap: .6rem; margin-top: .75rem; }
.card { background: var(--tile); border-radius: 8px; padding: .6rem .8rem; }
.card .label { font-size: .8rem; color: var(--muted); }
.card .val { font-size: 1.1rem; font-weight: 600; word-break: break-word; }
.bars { margin-top: .75rem; }
.bar { display: grid; grid-template-columns: minmax(110px, 190px) 1fr 70px; gap: .6rem;
       align-items: center; margin: .35rem 0; font-size: .9rem; }
.bar-track { background: var(--tile); border-radius: 6px; height: 12px; overflow: hidden; }
.bar-fill { background: var(--bar); height: 100%; }
.bar-val { text-align: right; color: var(--muted); }
.chart { margin-top: 1rem; }
.chart-grid { stroke: var(--chart-grid); stroke-width: 1; }
.chart-line { stroke: var(--chart-line); }
.chart-dot { fill: var(--chart-line); }
.chart-dot-bad { fill: var(--bad-fg); }
.chart-text { fill: var(--muted); font-size: 11px; }
@media print {
  .nav, form, .no-print { display: none !important; }
  body { padding: 0; }
  .box { box-shadow: none; max-width: none; }
}
"""

STYLE = (":root {" + LIGHT + "}\n:root[data-theme=\"dark\"] {" + DARK + "}\n"
         "@media print { :root, :root[data-theme=\"dark\"] {" + LIGHT + "} }\n" + BASE_CSS)

THEME_JS = """<script>
(function () {
  var theme = null;
  try { theme = localStorage.getItem('theme'); } catch (e) {}
  if (theme !== 'dark' && theme !== 'light') {
    theme = (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
  }
  document.documentElement.setAttribute('data-theme', theme);
})();
function applyThemeLabel() {
  var button = document.querySelector('.theme-btn');
  if (button) {
    button.textContent = document.documentElement.getAttribute('data-theme') === 'dark' ? 'Light mode' : 'Dark mode';
  }
}
function toggleTheme() {
  var next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  try { localStorage.setItem('theme', next); } catch (e) {}
  applyThemeLabel();
}
document.addEventListener('DOMContentLoaded', applyThemeLabel);
</script>"""

NAV = """<div class="nav">
  <div class="links">
    <a href="/">Check</a> <a href="/report">Report</a> <a href="/analyze">Performance</a>
    <a href="/seo">SEO</a> <a href="/tech">Tech</a> <a href="/privacy">Privacy</a>
    <a href="/redirects">Redirects</a> <a href="/popularity">Popularity</a>
    <a href="/history">History</a>
  </div>
  <button type="button" class="theme-btn" onclick="toggleTheme()"
          title="Switch between light and dark mode">Dark mode</button>
</div>"""


@app.context_processor
def inject_globals():
    return {"style": STYLE, "nav": NAV, "theme_js": THEME_JS}


# ------------------------------------------------------------------ templates

HEAD = """<meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">"""

BLOCK_MACRO = """{%- macro result_block(r) -%}
  {% if r.error %}
    <p class="error">{{ r.error }}</p>
  {% else %}
    {% if r.headline %}<p class="headline">{{ r.headline }}</p>{% endif %}

    {% if r.cards %}
    <div class="grid">
      {% for label, value in r.cards %}
      <div class="card"><div class="label">{{ label }}</div><div class="val">{{ value }}</div></div>
      {% endfor %}
    </div>
    {% endif %}

    {% if r.bars %}
    <div class="bars">
      {% for b in r.bars %}
      <div class="bar">
        <span>{{ b.label }}</span>
        <div class="bar-track"><div class="bar-fill" style="width: {{ b.pct }}%"></div></div>
        <span class="bar-val">{{ b.ms }} ms</span>
      </div>
      {% endfor %}
    </div>
    {% endif %}

    {% if r.chart %}<div class="chart">{{ r.chart|safe }}</div>{% endif %}

    {% if r.checks %}
    <table>
      <tr><th>Check</th><th>Result</th><th>Note</th></tr>
      {% for c in r.checks %}
      <tr>
        <td>{{ c.name }}</td>
        <td><span class="badge {{ c.level }}">{{ c.value }}</span></td>
        <td>{% if c.level != "good" %}{{ c.tip }}{% endif %}</td>
      </tr>
      {% endfor %}
    </table>
    {% endif %}

    {% set all_tables = ([r.table] if r.table else []) + (r.tables or []) %}
    {% for t in all_tables %}
    <h2>{{ t.title }}</h2>
    {% if t.rows %}
    <table>
      <tr>{% for h in t.headers %}<th>{{ h }}</th>{% endfor %}</tr>
      {% for row in t.rows %}
      <tr>{% for cell in row %}<td>{{ cell }}</td>{% endfor %}</tr>
      {% endfor %}
    </table>
    {% else %}
    <p class="hint">Nothing found.</p>
    {% endif %}
    {% endfor %}

    {% if r.note %}<p class="hint">{{ r.note }}</p>{% endif %}
  {% endif %}
{%- endmacro -%}
"""

PAGE = """<!doctype html>
<html lang="en">
<head>
  """ + HEAD + """
  <title>Website Tracker</title>
  <style id="page-css">{{ style|safe }}</style>
  {{ theme_js|safe }}
</head>
<body>
  <div class="box">
    <h1>Website Tracker</h1>
    {{ nav|safe }}
    <form method="post">
      <textarea name="urls" placeholder="One link per line&#10;example.com&#10;github.com">{{ raw }}</textarea>
      <p class="hint">Up to {{ max_urls }} links. You don't have to type https://.</p>
      <button type="submit">Check</button>
    </form>

    {% if error %}<p class="error">{{ error }}</p>{% endif %}

    {% if results %}
    <table>
      <tr><th>Link</th><th>Status</th><th>Time</th><th>Explanation</th></tr>
      {% for r in results %}
      <tr>
        <td>{{ r.url }}</td>
        <td><span class="badge {{ r.status }}">{{ r.status }}</span></td>
        <td>{% if r.ms != "" %}{{ r.ms }} ms{% else %}-{% endif %}</td>
        <td>{{ r.explanation }}</td>
      </tr>
      {% endfor %}
    </table>
    {% endif %}

    <div class="legend">
      {% for s in order %}
      <div><span class="badge {{ s }}">{{ s }}</span> {{ explanations[s] }}</div>
      {% endfor %}
    </div>
  </div>
</body>
</html>
"""

TOOL_PAGE = BLOCK_MACRO + """<!doctype html>
<html lang="en">
<head>
  """ + HEAD + """
  <title>{{ title }} - Website Tracker</title>
  <style id="page-css">{{ style|safe }}</style>
  {{ theme_js|safe }}
</head>
<body>
  <div class="box">
    <h1>{{ title }}</h1>
    {{ nav|safe }}
    <form method="post">
      <input type="text" name="url" value="{{ url }}" placeholder="example.com">
      <p class="hint">{{ hint }}</p>
      <button type="submit">Run</button>
    </form>
    {% if error %}<p class="error">{{ error }}</p>{% endif %}
    {% if r %}{{ result_block(r) }}{% endif %}
  </div>
</body>
</html>
"""

REPORT_PAGE = BLOCK_MACRO + """<!doctype html>
<html lang="en">
<head>
  """ + HEAD + """
  <title>Report - Website Tracker</title>
  <style id="page-css">{{ style|safe }}</style>
  {{ theme_js|safe }}
</head>
<body>
  <div class="box">
    <h1>Full report</h1>
    {{ nav|safe }}
    <form method="post">
      <input type="text" name="url" value="{{ url }}" placeholder="example.com">
      <p class="hint">Runs every check on one site and puts the results in one report. This sends
      around ten small requests to the site and can take 10-20 seconds.</p>
      <button type="submit">Create report</button>
    </form>
    {% if error %}<p class="error">{{ error }}</p>{% endif %}

    {% if report %}
      {% if report.error %}
        <p class="error">{{ report.error }}</p>
      {% else %}
      <div class="actions no-print">
        <button type="button" onclick="downloadReport()">Download report (HTML)</button>
        <button type="button" class="secondary" onclick="window.print()">Print / save as PDF</button>
      </div>

      <div id="report" data-host="{{ host }}">
        <h1>Website report</h1>
        <p class="hint">{{ report.url }} &middot; created {{ report.generated }}</p>
        {% if report.notice %}<p class="error">{{ report.notice }}</p>{% endif %}

        <h2>Summary</h2>
        <table>
          <tr><th>Section</th><th>Result</th></tr>
          {% for title, text, anchor in report.summary %}
          <tr><td><a href="#{{ anchor }}">{{ title }}</a></td><td>{{ text }}</td></tr>
          {% endfor %}
        </table>

        {% for s in report.sections %}
        <h2 id="{{ s.id }}">{{ s.title }}</h2>
        {{ result_block(s.r) }}
        {% endfor %}

        <p class="hint">Created with Website Tracker. Results are a snapshot from one request
        from one computer and can change.</p>
      </div>
      {% endif %}
    {% endif %}
  </div>

  <script>
  function downloadReport() {
    var el = document.getElementById('report');
    var css = document.getElementById('page-css').textContent;
    var host = (el.getAttribute('data-host') || 'site').replace(/[^a-z0-9.-]/gi, '_');
    var html = '<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8">' +
      '<meta name="viewport" content="width=device-width, initial-scale=1">' +
      '<title>Website report - ' + host + '</title><style>' + css + '</style></head>' +
      '<body><div class="box">' + el.innerHTML + '</div></body></html>';
    var blob = new Blob([html], {type: 'text/html'});
    var link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'website-report-' + host + '.html';
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }
  </script>
</body>
</html>
"""

HISTORY_PAGE = BLOCK_MACRO + """<!doctype html>
<html lang="en">
<head>
  """ + HEAD + """
  <title>History - Website Tracker</title>
  <style id="page-css">{{ style|safe }}</style>
  {{ theme_js|safe }}
</head>
<body>
  <div class="box">
    <h1>History</h1>
    {{ nav|safe }}

    {% if not summary %}
    <p class="hint">No records yet. Check a few links first.</p>
    {% else %}
    <h2>Response time chart</h2>
    <form method="get">
      <select name="site" onchange="this.form.submit()">
        {% for s in summary %}
        <option value="{{ s.url }}" {% if s.url == site %}selected{% endif %}>{{ s.url }}</option>
        {% endfor %}
      </select>
      <noscript><button type="submit">Show</button></noscript>
    </form>
    {% if chart %}
    <div class="grid">
      {% for label, value in stats %}
      <div class="card"><div class="label">{{ label }}</div><div class="val">{{ value }}</div></div>
      {% endfor %}
    </div>
    <div class="chart">{{ chart|safe }}</div>
    <p class="hint">Red dots are checks where the site was not UP. The chart shows the last 50 checks.</p>
    {% else %}
    <p class="hint">Check this site at least twice to see a chart.</p>
    {% endif %}

    <h2>Summary</h2>
    <table>
      <tr><th>Link</th><th>Checks</th><th>Uptime</th><th>Avg. time</th></tr>
      {% for s in summary %}
      <tr>
        <td>{{ s.url }}</td>
        <td>{{ s.checks }}</td>
        <td>{{ s.uptime }}%</td>
        <td>{% if s.avg_ms is not none %}{{ s.avg_ms }} ms{% else %}-{% endif %}</td>
      </tr>
      {% endfor %}
    </table>

    <h2>Last 20 records</h2>
    <table>
      <tr><th>Time</th><th>Link</th><th>Status</th><th>Response</th></tr>
      {% for r in recent %}
      <tr>
        <td>{{ r.timestamp.replace('T', ' ') }}</td>
        <td>{{ r.url }}</td>
        <td><span class="badge {{ r.status }}">{{ r.status }}</span></td>
        <td>{% if r.ms %}{{ r.ms }} ms{% else %}-{% endif %}</td>
      </tr>
      {% endfor %}
    </table>
    <p><a href="/history.csv">Download the full history (CSV)</a></p>
    {% endif %}
  </div>
</body>
</html>
"""


# ------------------------------------------------------------------ history helpers

def load_history():
    if not RESULTS_FILE.exists():
        return []
    with RESULTS_FILE.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def summarize(rows):
    stats = defaultdict(lambda: {"total": 0, "up": 0, "ms": []})
    for r in rows:
        s = stats[r["url"]]
        s["total"] += 1
        if r["status"] == "UP":
            s["up"] += 1
        if r["ms"]:
            s["ms"].append(int(r["ms"]))

    summary = []
    for url, s in stats.items():
        avg = round(sum(s["ms"]) / len(s["ms"])) if s["ms"] else None
        summary.append({
            "url": url,
            "checks": s["total"],
            "uptime": round(100 * s["up"] / s["total"]),
            "avg_ms": avg,
        })
    return summary


def chart_points(rows, site, limit=50):
    points = []
    for r in rows:
        if r["url"] == site and r["ms"]:
            label = r["timestamp"].replace("T", " ")[5:16]  # MM-DD HH:MM
            points.append((label, int(r["ms"]), r["status"] == "UP"))
    return points[-limit:]


# ------------------------------------------------------------------ routes

@app.route("/", methods=["GET", "POST"])
def index():
    results = []
    error = ""
    raw = ""
    if request.method == "POST":
        raw = request.form.get("urls", "")
        urls = [line.strip() for line in raw.splitlines() if line.strip()]
        if not urls:
            error = "Please enter at least one link."
        elif len(urls) > MAX_URLS:
            error = f"You can check at most {MAX_URLS} links."
        else:
            results = [check_url(u) for u in urls]
            save_results(results)
    return render_template_string(
        PAGE, results=results, error=error, raw=raw, max_urls=MAX_URLS,
        order=STATUS_ORDER, explanations=STATUS_EXPLANATIONS,
    )


def add_tool(path, title, hint, func):
    """Registers a simple one-link tool page."""
    def view():
        url = ""
        error = ""
        result = None
        if request.method == "POST":
            url = request.form.get("url", "").strip()
            if not url:
                error = "Please enter a link."
            else:
                result = func(url)
        return render_template_string(
            TOOL_PAGE, title=title, hint=hint, url=url, error=error, r=result,
        )

    view.__name__ = "tool_" + path
    app.add_url_rule("/" + path, view_func=view, methods=["GET", "POST"])


add_tool("analyze", "Performance analysis",
         "Measures connection and load times and rates the setup. One request for the page, "
         "this is not a load test.", performance_tool)
add_tool("seo", "SEO check",
         "Basic on-page SEO checks for one page (a few small extra requests).", seo_check)
add_tool("tech", "Tech detector",
         "Guesses what a site is built with, from its headers and page source.", detect_tech)
add_tool("privacy", "Privacy check",
         "Who else does this site talk to? Looks for third-party hosts, known trackers and "
         "cookies on the first page.", privacy_check)
add_tool("redirects", "Redirect tracer",
         "Follows redirects step by step and shows the time of each step.", trace_redirects)
add_tool("popularity", "Popularity",
         "Looks up the site's rank in the Tranco top 1M list (takes a few seconds).", popularity)


@app.route("/report", methods=["GET", "POST"])
def report_page():
    url = ""
    error = ""
    report = None
    host = ""
    if request.method == "POST":
        url = request.form.get("url", "").strip()
        if not url:
            error = "Please enter a link."
        else:
            report = build_report(url)
            host = urlparse(normalize_url(url)).hostname or "site"
    return render_template_string(
        REPORT_PAGE, url=url, error=error, report=report, host=host,
    )


@app.route("/history")
def history():
    rows = load_history()
    summary = summarize(rows)
    site = request.args.get("site", "")
    chart = ""
    stats = []
    if summary:
        known = [s["url"] for s in summary]
        if site not in known:
            site = max(summary, key=lambda s: s["checks"])["url"]
        points = chart_points(rows, site)
        chart = line_chart(points)
        if points:
            values = [p[1] for p in points]
            stats = [("Fastest", f"{min(values)} ms"),
                     ("Average", f"{round(sum(values) / len(values))} ms"),
                     ("Slowest", f"{max(values)} ms"),
                     ("Checks shown", str(len(values)))]
    return render_template_string(
        HISTORY_PAGE, summary=summary, recent=rows[-20:][::-1], site=site,
        chart=chart, stats=stats,
    )


@app.route("/history.csv")
def history_csv():
    text = RESULTS_FILE.read_text(encoding="utf-8") if RESULTS_FILE.exists() else ""
    return Response(text, mimetype="text/csv", headers={
        "Content-Disposition": "attachment; filename=website-tracker-history.csv"})


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")