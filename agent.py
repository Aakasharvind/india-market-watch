"""Route a dated briefing through the appropriate research tool."""
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

import market


class State(TypedDict, total=False):
    symbol: str
    session: int
    equity: float
    cash: float
    shares: int
    cap: float
    event: dict | None
    trace: list[str]
    result: dict[str, Any]


def find_event(state: State):
    candidates = [event for event in market.EVENTS
                  if state["session"] - 5 <= event["session"] <= state["session"]]
    event = next((item for item in reversed(candidates)
                  if item["symbol"] == state["symbol"]), None)
    if event is None:
        event = next((item for item in reversed(candidates)
                      if item["symbol"] == "MARKET"), None)
    return {"event": event, "trace": ["Look up issuer and market events as of the replay date"]}


def route(state: State):
    return state["event"]["kind"] if state["event"] else "quiet"


def earnings(state: State):
    event = state["event"]
    growth = event["reported_sales"] / event["prior_sales"] - 1
    detail = (f"Illustrative year-over-year sales change: {growth:+.1%}. "
              f"Operating margin moved from {event['prior_margin']}% to {event['reported_margin']}%.")
    return {"event": {**event, "detail": detail},
            "trace": [*state["trace"], "Compare the supplied year-over-year earnings figures"]}


def policy(state: State):
    event = state["event"]
    change = (event["reported_rate"] - event["prior_rate"]) * 100
    detail = (f"Illustrative rate change: {change:+.0f} basis points. "
              "Review funding costs in the next relevant bank disclosure.")
    return {"event": {**event, "detail": detail},
            "trace": [*state["trace"], "Compare the illustrative policy rates"]}


def listing(state: State):
    return {"trace": [*state["trace"], "Check listing date before reading available closes"]}


def score(state: State):
    report = market.brief(*(state[key] for key in
                            ("symbol", "session", "equity", "cash", "shares", "cap")))
    report.update(event=state["event"], trace=[
        *state["trace"], "Apply momentum rule to historical closes", "Size paper trade against cash and cap"
    ])
    return {"result": report}


workflow = StateGraph(State)
workflow.add_node("find_event", find_event)
workflow.add_node("earnings", earnings)
workflow.add_node("policy", policy)
workflow.add_node("listing", listing)
workflow.add_node("score", score)
workflow.add_edge(START, "find_event")
workflow.add_conditional_edges("find_event", route,
                               {"earnings": "earnings", "policy": "policy",
                                "listing": "listing", "quiet": "score"})
for node in ("earnings", "policy", "listing"):
    workflow.add_edge(node, "score")
workflow.add_edge("score", END)
graph = workflow.compile()


def run(symbol, session, equity, cash, shares, cap):
    return graph.invoke(dict(symbol=symbol, session=session, equity=equity,
                             cash=cash, shares=shares, cap=cap))["result"]
