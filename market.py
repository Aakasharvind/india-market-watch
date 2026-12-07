"""Deterministic synthetic market and a date-ordered paper strategy."""
import math
import random
from datetime import date, timedelta

SYMBOLS = ("ITC", "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN",
           "BHARTIARTL", "LT", "AXISBANK", "KOTAKBANK", "HINDUNILVR", "ASIANPAINT",
           "MARUTI", "TATAMOTORS", "SUNPHARMA", "NTPC", "POWERGRID", "ULTRACEMCO", "TITAN")
DISCOVERY = "DEMOIPO"
HORIZON = 20
FEE = 0.001
START = date(2025, 1, 1)
DATES = tuple(day.isoformat() for offset in range(230)
              if (day := START + timedelta(days=offset)).weekday() < 5)
LAST = len(DATES) - 1


def make_prices():
    rng = random.Random(2197)
    return {
        symbol: tuple(round(160 + index * 34 + session * ((index % 5) - 1) * 0.65
                            + 7 * math.sin(session / 8 + index) + rng.uniform(-3, 3), 2)
                      for session in range(len(DATES)))
        for index, symbol in enumerate((*SYMBOLS, DISCOVERY))
    }


PRICES = make_prices()
LISTING = LAST - 5
ITC_EVENT = LAST - 2
RATES_EVENT = LAST - 1
EVENTS = (
    {"session": LISTING, "kind": "listing", "symbol": DISCOVERY,
     "title": "New listing enters the discovery list",
     "detail": "Illustrative listing announcement. Trading history begins on the listing date."},
    {"session": ITC_EVENT, "kind": "earnings", "symbol": "ITC",
     "title": "Illustrative quarterly results",
     "prior_sales": 100, "reported_sales": 106, "prior_margin": 33, "reported_margin": 31},
    {"session": RATES_EVENT, "kind": "policy", "symbol": "MARKET",
     "title": "Illustrative monetary policy update",
     "prior_rate": 6.0, "reported_rate": 6.0},
)


def inspect(symbol, session):
    start = LISTING if symbol == DISCOVERY else 0
    history = PRICES[symbol][start:session + 1]
    price = history[-1] if history else None
    momentum = price / history[-HORIZON - 1] - 1 if len(history) > HORIZON else None
    direction = ("Insufficient history" if momentum is None else
                 "Up" if momentum >= 0.035 else "Down" if momentum <= -0.035 else "Neutral")
    return price, momentum, direction


def paper_order(price, direction, equity, cash, shares, cap):
    if direction == "Down" and shares:
        return "Sell", -shares
    if direction == "Up" and price:
        room = max(0, equity * cap / 100 - shares * price)
        quantity = max(0, math.floor(min(room / price, cash / (price * (1 + FEE)))))
        if quantity:
            return "Buy", quantity
    return ("Hold" if shares else "Wait"), 0


def brief(symbol, session, equity, cash, shares, cap):
    price, momentum, direction = inspect(symbol, session)
    action, quantity = paper_order(price, direction, equity, cash, shares, cap)
    return dict(symbol=symbol, date=DATES[session], price=price, momentum=momentum,
                direction=direction, action=action, quantity=quantity,
                trade_value=round(abs(quantity) * price, 2) if quantity else 0)


def evaluate(symbol):
    """Use yesterday's signal, execute today, and mark positions at today's close."""
    cash = initial = 100_000
    shares = 0
    peak = initial
    worst = 0
    trades = 0
    for session in range(HORIZON + 1, len(DATES)):
        price = PRICES[symbol][session]
        _, _, direction = inspect(symbol, session - 1)
        _, quantity = paper_order(price, direction, cash + shares * price, cash, shares, 100)
        cash -= quantity * price + abs(quantity) * price * FEE
        shares += quantity
        trades += bool(quantity)
        value = cash + shares * price
        peak = max(peak, value)
        worst = max(worst, 1 - value / peak)
    entry = PRICES[symbol][HORIZON + 1]
    units = math.floor(initial / (entry * (1 + FEE)))
    baseline = initial - units * entry * (1 + FEE) + units * PRICES[symbol][-1]
    return dict(symbol=symbol, strategy_return=value / initial - 1,
                baseline_return=baseline / initial - 1, max_drawdown=worst, trades=trades,
                fee=FEE, first_date=DATES[HORIZON + 1], last_date=DATES[-1])
