"""Serve the demo and record repeatable briefing snapshots."""
import argparse
import json
import math
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

import agent
import market

ROOT = Path(__file__).resolve().parent


def optional_summary(report):
    model = os.environ.get("MARKET_OLLAMA_MODEL")
    if not model:
        return None
    body = {"model": model, "stream": False,
            "prompt": "Explain this synthetic event and rule-based paper signal in two short sentences. "
                      "Use only the supplied facts. Add no numbers, predictions, or advice. "
                      + json.dumps({key: report[key] for key in ("event", "direction", "action")})}
    try:
        request = Request("http://127.0.0.1:11434/api/generate",
                          data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=20) as response:
            return json.load(response)["response"]
    except (OSError, ValueError, KeyError):
        return None


def snapshot(db):
    reports = [agent.run(symbol, market.LAST, 100_000, 100_000, 0, 5)
               for symbol in (*market.SYMBOLS, market.DISCOVERY)]
    with closing(sqlite3.connect(db)) as connection, connection:
        connection.execute("CREATE TABLE IF NOT EXISTS briefs (replay_date TEXT PRIMARY KEY, payload TEXT)")
        connection.execute("INSERT OR REPLACE INTO briefs VALUES (?, ?)",
                           (market.DATES[-1], json.dumps(reports)))
    return reports


class Handler(BaseHTTPRequestHandler):
    def send(self, status, content, content_type="application/json"):
        body = json.dumps(content).encode() if content_type == "application/json" else content
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        params = parse_qs(url.query)
        if url.path == "/":
            self.send(200, (ROOT / "dashboard.html").read_bytes(), "text/html; charset=utf-8")
            return
        if url.path == "/poster.png" and (ROOT / "poster.png").is_file():
            self.send(200, (ROOT / "poster.png").read_bytes(), "image/png")
            return
        if url.path == "/api/watchlist":
            self.send(200, {"core": market.SYMBOLS, "discovery": market.DISCOVERY,
                            "dates": market.DATES})
            return
        if url.path not in ("/api/brief", "/api/evaluate"):
            self.send(404, {"error": "Unknown endpoint"})
            return
        try:
            symbol = params.get("symbol", ["ITC"])[0].upper()
            if symbol not in market.PRICES:
                raise ValueError("Unknown ticker")
            if url.path == "/api/evaluate":
                if symbol == market.DISCOVERY:
                    raise ValueError("Discovery ticker has insufficient history for evaluation")
                self.send(200, market.evaluate(symbol))
                return
            session = market.DATES.index(params.get("date", [market.DATES[-1]])[0])
            equity = float(params.get("equity", ["100000"])[0])
            cash = float(params.get("cash", ["95000"])[0])
            shares = int(params.get("shares", ["0"])[0])
            cap = float(params.get("cap", ["5"])[0])
            if not all(map(math.isfinite, (equity, cash, cap))) or not (
                0 < equity <= 1e12 and 0 <= cash <= equity
                and 0 <= shares <= 1_000_000 and 0 < cap <= 100
            ):
                raise ValueError("Enter valid paper portfolio inputs")
            price, _, _ = market.inspect(symbol, session)
            if shares and price is not None and cash + shares * price > equity + 0.01:
                raise ValueError("Cash plus this holding exceeds total portfolio value")
            result = agent.run(symbol, session, equity, cash, shares, cap)
            if params.get("explain") == ["1"]:
                result["ai_summary"] = optional_summary(result)
            self.send(200, result)
        except (ValueError, OverflowError) as error:
            self.send(400, {"error": str(error)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--db", default=str(ROOT / "briefs.sqlite3"))
    args = parser.parse_args()
    if args.snapshot:
        reports = snapshot(args.db)
        print(f"Saved {len(reports)} replay briefings for {market.DATES[-1]} to {args.db}")
    else:
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            print(f"Market Watch at http://127.0.0.1:{args.port}", flush=True)
            server.serve_forever()
