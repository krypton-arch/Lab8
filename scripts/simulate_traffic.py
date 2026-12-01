"""Simple traffic generator to exercise normal, slow, and error endpoints."""

import argparse
import time
import urllib.error
import urllib.request


def call_endpoint(base_url: str, path: str, method: str = "GET") -> int:
    """Send an HTTP request and return the status code without failing on 5xx."""
    req = urllib.request.Request(f"{base_url}{path}", method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except urllib.error.URLError as exc:
        print(f"Connection error calling {path}: {exc}")
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate test traffic for Lab8 app")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of sample-app")
    parser.add_argument(
        "--mode",
        choices=["normal", "errors", "slow", "mixed"],
        default="normal",
        help="Traffic pattern to generate",
    )
    parser.add_argument("--duration", type=int, default=60, help="Duration in seconds")
    parser.add_argument("--interval", type=float, default=0.5, help="Delay between requests (seconds)")
    args = parser.parse_args()

    print(f"Sending '{args.mode}' traffic to {args.url} for {args.duration}s...")
    deadline = time.time() + args.duration
    count = 0

    while time.time() < deadline:
        count += 1
        if args.mode == "normal":
            path, method = ("/orders", "POST") if count % 3 == 0 else ("/items", "GET")
        elif args.mode == "errors":
            path, method = ("/error", "GET") if count % 2 == 0 else ("/items", "GET")
        elif args.mode == "slow":
            path, method = "/slow?delay=1.2", "GET"
        else:  # mixed
            if count % 5 == 0:
                path, method = "/error", "GET"
            elif count % 4 == 0:
                path, method = "/slow?delay=0.8", "GET"
            elif count % 3 == 0:
                path, method = "/orders", "POST"
            else:
                path, method = "/items", "GET"

        status = call_endpoint(args.url, path, method=method)
        print(f"[{count}] {method} {path} -> {status}")
        time.sleep(args.interval)

    print(f"Done. Sent {count} requests.")


if __name__ == "__main__":
    main()
