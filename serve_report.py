"""
Serve the generated HTTP API test report over HTTP.
"""
import functools
import os
import socket
from http.server import HTTPServer, SimpleHTTPRequestHandler

from core import config


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main():
    config.load()
    port = int(config.get("report", "port", default=9090))
    report_file = config.get("report", "html_file", default="test_report_v2.html")
    reports_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")

    if not os.path.isdir(reports_dir):
        print(f"Report directory does not exist: {reports_dir}")
        return

    handler = functools.partial(SimpleHTTPRequestHandler, directory=reports_dir)
    server = HTTPServer(("0.0.0.0", port), handler)

    local_ip = get_local_ip()
    print("=" * 50)
    print("  Test report server started")
    print("=" * 50)
    print(f"  Local: http://127.0.0.1:{port}/{report_file}")
    print(f"  LAN:   http://{local_ip}:{port}/{report_file}")
    print("=" * 50)
    print("  Press Ctrl+C to stop")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped")
        server.server_close()


if __name__ == "__main__":
    main()
