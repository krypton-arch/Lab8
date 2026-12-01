"""Lightweight mock Alertmanager webhook receiver for local lab verification."""

from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

RECEIVED_ALERTS: deque = deque(maxlen=100)
NOTIFICATION_COUNTS: dict[str, int] = {"critical": 0, "warning": 0, "other": 0}
LOCK = threading.Lock()


class AlertReceiverHandler(BaseHTTPRequestHandler):
    """Handle Alertmanager webhook POSTs and inspection GET endpoints."""

    def _send_json(self, status_code: int, payload: object) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
            return

        if self.path == "/alerts":
            with LOCK:
                data = list(RECEIVED_ALERTS)
            self._send_json(200, {"count": len(data), "notifications": data})
            return

        if self.path == "/metrics":
            with LOCK:
                lines = [
                    "# HELP alert_receiver_notifications_total Total Alertmanager webhook notifications received",
                    "# TYPE alert_receiver_notifications_total counter",
                ]
                for severity, count in NOTIFICATION_COUNTS.items():
                    lines.append(
                        f'alert_receiver_notifications_total{{severity="{severity}"}} {count}'
                    )
                body = ("\n".join(lines) + "\n").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if not self.path.startswith("/webhook"):
            self._send_json(404, {"error": "Not found"})
            return

        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length)

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Invalid JSON payload"})
            return

        timestamp = datetime.now(timezone.utc).isoformat()
        alerts = payload.get("alerts", [])
        status = payload.get("status", "unknown")

        with LOCK:
            RECEIVED_ALERTS.appendleft(
                {
                    "received_at": timestamp,
                    "route_path": self.path,
                    "status": status,
                    "receiver": payload.get("receiver"),
                    "alerts": alerts,
                }
            )
            for alert in alerts:
                sev = alert.get("labels", {}).get("severity", "other")
                key = sev if sev in NOTIFICATION_COUNTS else "other"
                NOTIFICATION_COUNTS[key] += 1

        print(f"\n[{timestamp}] === Alertmanager Webhook ({self.path}) | status={status} ===", flush=True)
        for alert in alerts:
            labels = alert.get("labels", {})
            annotations = alert.get("annotations", {})
            print(
                f"  - [{alert.get('status', status).upper()}] "
                f"{labels.get('alertname', 'unknown')} "
                f"(severity={labels.get('severity', 'n/a')}, job={labels.get('job', 'n/a')}): "
                f"{annotations.get('summary', '')}",
                flush=True,
            )

        self._send_json(200, {"status": "received", "alerts_processed": len(alerts)})

    def log_message(self, format: str, *args: object) -> None:
        # Keep stdout clean so alert notifications stand out clearly
        return


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", 5001), AlertReceiverHandler)
    print("Mock Alertmanager webhook receiver listening on :5001", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
