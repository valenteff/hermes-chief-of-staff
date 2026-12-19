"""Aggregate-only export for a dashboard and a private exception route."""
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo


def redacted(app):
    result = []
    for row in app.portfolio():
        safe = {k: row[k] for k in ("project", "owner", "mode", "health", "as_of", "missing",
                "failed", "values", "delta", "next_review", "stats", "alerts", "wakes_today")}
        plan = row["plan"]
        safe["plan"] = {k:plan[k] for k in ("id","metric","target","state") } if plan else None
        result.append(safe)
    return {"schema":"chief_of_staff.1","generated_at":int(app.clock()),"projects":result}


def dashboard(app):
    tz = ZoneInfo(app.cfg["timezone"])
    def stamp(t):
        return datetime.fromtimestamp(t, tz).strftime("%d %b %H:%M %Z") if t else "—"
    def esc(text):
        return escape(str(text))
    data = redacted(app)
    cards = []
    for p in data["projects"]:
        rows = []
        for k, rule in app.project(p["project"])["metrics"].items():
            value = p["values"].get(k)
            status = "unknown" if k in p["missing"] else "attention" if k in p["failed"] else "healthy"
            rows.append(f'<tr><td>{esc(k)}</td><td class="{status}">{esc(value if value is not None else "—")}</td>'
                        f'<td>{esc(rule["target"])}</td><td>{esc(p["delta"].get(k,"—"))}</td></tr>')
        plan = p["plan"]
        focus = (f'{plan["state"]} · {plan["metric"]} {plan["target"]}' if plan else "No open plan")
        stats = p["stats"]
        review = ("monitor only" if p["mode"] != "manage" else
                  "due when eligible" if p["next_review"] <= data["generated_at"] else stamp(p["next_review"]))
        cards.append(f"""<section><header><b>{esc(p['project'])}</b>
        <strong class="{p['health']}">{p['health']}</strong></header>
        <p>{esc(p['owner'])} · {p['mode']} · {len(p['alerts'])} unacknowledged</p>
        <h2>{esc(focus)}</h2><p>Evidence {stamp(p["as_of"])}<br>Review {review}</p>
        <table><tr><th>Metric</th><th>Now</th><th>Goal</th><th>Δ</th></tr>{''.join(rows)}</table>
        <p>{stats["reviews"]} reviews · {stats["verified"]} verified outcomes · {stats["owner_first"]} owner discoveries</p>
        </section>""")
    return """<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Hermes Chief of Staff • Portfolio</title><style>
*{box-sizing:border-box}body{margin:4vw;background:#f3f3ec;color:#142f2c;font:16px system-ui}
h1{font-size:2.5rem;margin:0}main{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr))}
section{background:white;border-radius:16px;padding:20px;overflow-wrap:anywhere}
header{display:flex;justify-content:space-between;align-items:center}b{font-size:1.6rem}
strong{font-size:.85rem;text-transform:uppercase;letter-spacing:1px}h2{font-size:1rem}
p{font-size:14px;color:#4a615d;line-height:1.6}table{border-collapse:collapse;width:100%;font:13px ui-monospace,monospace}
td,th{text-align:right;padding:8px 2px;border-bottom:1px solid #dde5de}td:first-child,th:first-child{text-align:left;max-width:10em}
.healthy{color:#067854}.attention,.unknown{color:#915200}.blocked{color:#b80f35}
</style><h1>Hermes Chief of Staff / Portfolio</h1><p>Local snapshot · """ + stamp(data["generated_at"]) +         " · Δ from previous sample · — unavailable</p><main>" + "".join(cards) + "</main></html>"
