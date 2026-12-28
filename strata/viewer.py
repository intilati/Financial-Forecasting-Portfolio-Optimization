"""A static dashboard and an optional read-only loopback server."""

from pathlib import Path
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def render():
    import plotly
    from .sec import atomic
    from .book import FUNDS, COLUMNS
    from .evidence import verify, read

    data = verify()
    bundle = dict(
        studies=data,
        funds=FUNDS,
        columns=COLUMNS,
        audit=read("results/audit.json"),
        csv=Path("results/performance.csv").read_text(encoding="utf8"),
    )
    payload = json.dumps(bundle, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c"
    )
    plot = (Path(plotly.__file__).parent / "package_data/plotly.min.js").read_text(
        encoding="utf8"
    )
    page = Path("web/index.html").read_text(encoding="utf8")
    page = (
        page.replace("/*CHARTS*/", plot.replace("</script>", "<\\/script>"))
        .replace("/*DATA*/", payload)
        .replace("/*APP*/", Path("web/app.js").read_text(encoding="utf8"))
    )
    atomic("Dashboard.html", page)


def serve(port):
    content = Path("Dashboard.html").read_bytes()

    class Local(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

    with ThreadingHTTPServer(("127.0.0.1", port), Local) as server:
        print(f"Open http://127.0.0.1:{port}/  |  Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    render()
