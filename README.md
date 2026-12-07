# India Market Watch

![Development poster](poster.png)

A local agentic market research demo for a curated watchlist of 20 Indian companies and one fictional discovery ticker. All closes, dates used for the simulated events, and event figures are synthetic. Signals are hypothetical and the app has no brokerage integration.

## Run locally

Requires Python 3.11 or later.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:8765. Try ITC, HDFCBANK, and DEMOIPO on the latest replay date to see the earnings, policy, and listing routes. Pick an early replay date to see insufficient history.

### Optional Ollama

Start Ollama locally, pull a model such as `qwen2.5:3b`, then launch the app with `MARKET_OLLAMA_MODEL=qwen2.5:3b python app.py`. Enable the explanation checkbox in the dashboard. Ollama sees only the selected synthetic event and the direction and action labels. The deterministic graph and sizing remain usable if Ollama is unavailable.

## How it was built

1. Seed deterministic synthetic closes and date-stamped earnings, monetary policy, and listing events.
2. Use LangGraph to retrieve applicable events and route through earnings, policy, listing, or quiet-day branches. Serve the brief, watchlist, and replay results through JSON endpoints.
3. Generate an up, neutral, or down momentum signal from the trailing 20 sessions and calculate a whole-share paper action from cash, the current holding, fees, and the position cap. Display the evidence and trace.
4. Replay each core ticker independently. Execute at the following synthetic close and compare with buy and hold over the same period. Show return, maximum drawdown, and trade count.
5. Save a briefing with `python app.py --snapshot`. A local scheduler can invoke that command using the repository's absolute paths. Re-running the demo upserts the same replay date. The default is on-demand execution.

The event provides context for the briefing. The directional rule uses closes only. The 3.5% momentum threshold is an illustrative heuristic and the 20 sessions are its lookback window, not a validated forecast horizon. Replay uses a fully allocated single-ticker strategy and reports end-of-period marked values. Dashboard sizing separately uses the selected paper portfolio and cap.

## APIs

| Endpoint | Output |
| --- | --- |
| `GET /api/watchlist` | Core tickers, discovery ticker, and replay dates |
| `GET /api/brief?symbol=ITC&equity=100000&cash=95000&shares=0&cap=5` | Evidence, tool trace, directional signal, and paper trade |
| `GET /api/evaluate?symbol=ITC` | Strategy return, benchmark return, fees, and drawdown |

Add `date=YYYY-MM-DD` to select a replay session and `explain=1` to request an Ollama explanation.

## Live-data milestone

Use timestamped exchange disclosures and licensed historical closes, with a point-in-time watchlist and listing universe. Add source links, stale-feed detection, and a daily scheduler only once ingestion is verified. Validate signals on unseen historical periods before interpreting them as predictions.
