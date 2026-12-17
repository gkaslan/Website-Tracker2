from html import escape


def line_chart(points, width=640, height=240):
    """points: list of (label, value_in_ms, ok). Returns an inline SVG string.

    Colors come from CSS classes so the chart follows the light/dark theme.
    """
    if len(points) < 2:
        return ""
    left, right, top, bottom = 56, 16, 16, 36
    plot_w, plot_h = width - left - right, height - top - bottom
    top_value = (max(p[1] for p in points) * 1.1) or 1

    def x(i):
        return left + plot_w * i / (len(points) - 1)

    def y(value):
        return top + plot_h * (1 - value / top_value)

    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
             f'aria-label="Response time chart">']
    for fraction in (0, 0.5, 1):
        gy = top + plot_h * (1 - fraction)
        parts.append(f'<line class="chart-grid" x1="{left}" y1="{gy:.1f}" '
                     f'x2="{width - right}" y2="{gy:.1f}"/>')
        parts.append(f'<text class="chart-text" x="{left - 8}" y="{gy + 4:.1f}" '
                     f'text-anchor="end">{round(top_value * fraction)} ms</text>')
    line = " ".join(f"{x(i):.1f},{y(p[1]):.1f}" for i, p in enumerate(points))
    parts.append(f'<polyline class="chart-line" fill="none" stroke-width="2" points="{line}"/>')
    for i, (label, value, ok) in enumerate(points):
        css = "chart-dot" if ok else "chart-dot chart-dot-bad"
        parts.append(f'<circle class="{css}" cx="{x(i):.1f}" cy="{y(value):.1f}" r="3.5">'
                     f'<title>{escape(label)}: {value} ms</title></circle>')
    parts.append(f'<text class="chart-text" x="{left}" y="{height - 10}" '
                 f'text-anchor="start">{escape(points[0][0])}</text>')
    parts.append(f'<text class="chart-text" x="{width - right}" y="{height - 10}" '
                 f'text-anchor="end">{escape(points[-1][0])}</text>')
    parts.append("</svg>")
    return "".join(parts) 