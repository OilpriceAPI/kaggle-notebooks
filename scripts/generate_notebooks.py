#!/usr/bin/env python3
"""Generate deterministic, output-free Kaggle notebooks from reviewed source cells."""

from __future__ import annotations

import json
from pathlib import Path
from textwrap import indent
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parents[1]
SDK_VERSION = "1.17.0"
CONTRACT_VERSION = "2026-07-18"
SUPPORT_SOURCE = (ROOT / "scripts" / "notebook_support.py").read_text()


def source_lines(source: str) -> List[str]:
    return source.strip().splitlines(keepends=True)


def markdown(cell_id: str, source: str) -> Dict[str, Any]:
    return {
        "cell_type": "markdown",
        "id": cell_id,
        "metadata": {},
        "source": source_lines(source),
    }


def code(cell_id: str, source: str) -> Dict[str, Any]:
    return {
        "cell_type": "code",
        "execution_count": None,
        "id": cell_id,
        "metadata": {},
        "outputs": [],
        "source": source_lines(source),
    }


INSTALL_CELL = (
    f"""%pip install -q "oilpriceapi[pandas]=={SDK_VERSION}" matplotlib seaborn"""
)

IMPORT_CELL = """from datetime import datetime, timedelta, timezone

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from oilpriceapi import OilPriceAPI

sns.set_theme(style="whitegrid")
EXECUTED_AT = datetime.now(timezone.utc)
END_DATE = EXECUTED_AT.date()
START_DATE = END_DATE - timedelta(days=90)
HISTORY_METHOD = "GET /v1/prices/historical with interval=daily"
print(f"Notebook execution (UTC): {EXECUTED_AT.isoformat()}")"""

RECOVERY_MARKDOWN = """## Recovery contract

The notebook fails closed and gives a next action for these states. It never prints
the API key, raw account response, or customer identifiers.

| State | Notebook code | Next action |
| --- | --- | --- |
| Missing Kaggle secret | `MISSING_SECRET` | Attach `OILPRICEAPI_KEY` through Kaggle Add-ons > Secrets. |
| HTTP 401 | `INVALID_KEY` | Replace the key in Secrets or the OilPriceAPI dashboard. |
| HTTP 402 on history | `UPGRADE_REQUIRED` | History needs a paid plan or active trial. The notebook prints the API's explanation and the pricing link, keeps the latest-price context, and skips the historical sections. |
| HTTP 403 | `LOCKED_DATASET` | Review account dataset access. |
| HTTP 429 | `RATE_LIMITED` | Wait for the API-provided reset window. |
| Timeout | `TIMEOUT` | Reduce the range, retry once, then check service status. |
| Empty success | `EMPTY_RESPONSE` | Adjust the range or code; do not chart an empty result. |
| Malformed success | `MALFORMED_RESPONSE` | Stop analysis and contact support with the request ID. |
"""

RECOVERY_ASSERTIONS = """assert recovery_for_status(401)[0] == "INVALID_KEY"
assert recovery_for_status(402)[0] == "UPGRADE_REQUIRED"
assert recovery_for_status(403)[0] == "LOCKED_DATASET"
assert recovery_for_status(429)[0] == "RATE_LIMITED"
assert recovery_for_exception(TimeoutError())[0] == "TIMEOUT"

for bad_payload in ({"data": []}, {"data": {"prices": []}}, {"data": {"prices": "bad"}}):
    try:
        extract_history(bad_payload, "BRENT_CRUDE_USD")
    except NotebookDataError as error:
        assert str(error).startswith(("EMPTY_RESPONSE", "MALFORMED_RESPONSE"))
    else:
        raise AssertionError("Invalid history payload was not rejected")

print("Recovery contract checks passed without making extra API requests.")"""

FETCH_HELPERS = """def fetch_symbol(client, symbol):
    latest_payload = safe_request(
        lambda: client.request(
            "GET",
            "/v1/prices/latest",
            params={"by_code": symbol},
            timeout=30,
        )
    )
    try:
        history_payload = safe_history_request(
            lambda: client.request(
            "GET",
                "/v1/prices/historical",
                params={
                    "by_code": symbol,
                    "start_date": START_DATE.isoformat(),
                    "end_date": END_DATE.isoformat(),
                    "interval": "daily",
                    "per_page": 500,
                },
                timeout=30,
            )
        )
    except HistoryAccessRequired as notice:
        # Free accounts: history is a paid feature (402). Keep the latest record.
        return extract_latest(latest_payload, symbol), None, str(notice)
    return (
        extract_latest(latest_payload, symbol),
        extract_history(history_payload, symbol),
        None,
    )


def history_frame(records):
    frame = pd.DataFrame(records)
    frame["api_timestamp"] = pd.to_datetime(frame["api_timestamp"], utc=True)
    frame["api_date"] = frame["api_timestamp"].dt.floor("D")
    frame = frame.sort_values("api_timestamp").groupby("api_date", as_index=False).tail(1)
    return frame.set_index("api_date").sort_index()


def print_context(latest_rows, history_rows):
    context = pd.DataFrame(latest_rows)[
        [
            "symbol",
            "price",
            "currency",
            "unit",
            "source",
            "api_timestamp",
            "timestamp_field",
            "freshness",
        ]
    ]
    print("Latest-available record context; inspect timestamp and freshness before use:")
    print(context.to_string(index=False))
    if any(rows is None for rows in history_rows):
        print("History: not included in this account's access (HTTP 402); see the notice below.")
        return
    print(f"Requested API record date range: {START_DATE} to {END_DATE}")
    print(f"History method: {HISTORY_METHOD}")
    print(f"History records returned: {sum(len(rows) for rows in history_rows)}")
    print("Limitation: cadence, history depth, and access vary by source, market hours, dataset, and account.")


def skip_without_history():
    if HISTORY_AVAILABLE:
        return False
    print("Skipped: this section needs historical prices, which require a paid plan.")
    print(f"Upgrade: {PRICING_URL}")
    return True"""


SPREAD_INTRO = """# WTI and Brent Spread Analysis

This notebook compares API-timestamped WTI and Brent records returned by OilPriceAPI.
It is an educational analysis, not a trading signal or investment recommendation.

- SDK: `oilpriceapi[pandas]==1.17.0`
- Authentication: Kaggle Secrets label `OILPRICEAPI_KEY`
- Access: latest prices work on every plan. Historical prices need a paid plan or
  active trial; on other accounts the history request returns HTTP 402 and the
  notebook shows the latest-price context, the API's explanation, and the
  [pricing page](https://www.oilpriceapi.com/pricing?utm_source=kaggle&utm_medium=notebook&utm_campaign=history_gate).
- [Reviewed product facts](https://api.oilpriceapi.com/product-facts.json) (contract 2026-07-18)
- [Current API documentation](https://docs.oilpriceapi.com/api-reference/prices/latest)
- [Data usage policy](https://www.oilpriceapi.com/legal/data-usage)

Latest available values include API timestamps. Cadence, history depth, and access
vary by source, market hours, dataset, and account entitlement. Stored outputs are
cleared in the repository copy; every public result must show its execution time."""

SPREAD_FETCH = """api_key = get_api_key()
with OilPriceAPI(api_key=api_key, timeout=30, max_retries=1, enable_telemetry=False) as client:
    wti_latest, wti_records, history_notice = fetch_symbol(client, "WTI_USD")
    brent_latest, brent_records, brent_notice = fetch_symbol(client, "BRENT_CRUDE_USD")

history_notice = history_notice or brent_notice
HISTORY_AVAILABLE = history_notice is None
print_context([wti_latest, brent_latest], [wti_records, brent_records])
if history_notice:
    print()
    print(history_notice)"""

SPREAD_ANALYSIS = """wti = history_frame(wti_records).rename(columns={"price": "WTI"})
brent = history_frame(brent_records).rename(columns={"price": "Brent"})

for label, frame in (("WTI", wti), ("Brent", brent)):
    if frame["currency"].nunique() != 1 or frame["unit"].nunique() != 1:
        raise NotebookDataError(f"MIXED_UNITS: {label} records cannot be compared safely.")

if wti["currency"].iloc[0] != brent["currency"].iloc[0] or wti["unit"].iloc[0] != brent["unit"].iloc[0]:
    raise NotebookDataError("INCOMPATIBLE_UNITS: WTI and Brent require explicit conversion before comparison.")

spread = wti[["WTI"]].join(brent[["Brent"]], how="inner")
if spread.empty:
    raise NotebookDataError("EMPTY_RESPONSE: no aligned API dates were returned.")
spread["Spread"] = spread["Brent"] - spread["WTI"]
spread["Spread_Pct"] = np.where(spread["WTI"] != 0, spread["Spread"] / spread["WTI"] * 100, np.nan)

print(f"Aligned API dates: {len(spread)}")
print(f"Last aligned API date: {spread.index.max().date()}")
print(spread.tail().to_string())"""

SPREAD_PLOT = """fig, (ax_price, ax_spread) = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
ax_price.plot(spread.index, spread["WTI"], label="WTI", linewidth=2)
ax_price.plot(spread.index, spread["Brent"], label="Brent", linewidth=2)
ax_price.set_ylabel(f"Price ({wti['currency'].iloc[0]}/{wti['unit'].iloc[0]})")
ax_price.set_title("WTI and Brent by API timestamp")
ax_price.legend()

ax_spread.plot(spread.index, spread["Spread"], color="#237a57", linewidth=2)
ax_spread.axhline(0, color="#4b5563", linestyle="--", linewidth=1)
ax_spread.set_ylabel(f"Brent - WTI ({wti['currency'].iloc[0]}/{wti['unit'].iloc[0]})")
ax_spread.set_xlabel("API record date (UTC)")
ax_spread.set_title("Observed spread in the requested window")
plt.tight_layout()
plt.show()

summary = spread["Spread"].describe()[["count", "mean", "std", "min", "max"]]
print("Descriptive spread statistics for this execution:")
print(summary.to_string())"""

TECHNICAL_INTRO = """# API-Timestamped Brent Technical Indicators

This notebook calculates descriptive indicators from Brent records returned by
OilPriceAPI. Indicators summarize the requested sample; they do not forecast prices
or constitute a trading or investment recommendation.

- SDK: `oilpriceapi[pandas]==1.17.0`
- Authentication: Kaggle Secrets label `OILPRICEAPI_KEY`
- Access: latest prices work on every plan. Historical prices need a paid plan or
  active trial; on other accounts the history request returns HTTP 402 and the
  notebook shows the latest-price context, the API's explanation, and the
  [pricing page](https://www.oilpriceapi.com/pricing?utm_source=kaggle&utm_medium=notebook&utm_campaign=history_gate).
- [Reviewed product facts](https://api.oilpriceapi.com/product-facts.json) (contract 2026-07-18)
- [Current API documentation](https://docs.oilpriceapi.com/api-reference/prices/latest)
- [Data usage policy](https://www.oilpriceapi.com/legal/data-usage)

Latest available values include API timestamps. Cadence, history depth, and access
vary by source, market hours, dataset, and account entitlement. Stored outputs are
cleared in the repository copy; every public result must show its execution time."""

TECHNICAL_FETCH = """api_key = get_api_key()
with OilPriceAPI(api_key=api_key, timeout=30, max_retries=1, enable_telemetry=False) as client:
    brent_latest, brent_records, history_notice = fetch_symbol(client, "BRENT_CRUDE_USD")

HISTORY_AVAILABLE = history_notice is None
print_context([brent_latest], [brent_records])
if history_notice:
    print()
    print(history_notice)"""

TECHNICAL_ANALYSIS = """history = history_frame(brent_records)
if history["currency"].nunique() != 1 or history["unit"].nunique() != 1:
    raise NotebookDataError("MIXED_UNITS: indicator input contains multiple currencies or units.")
if len(history) < 50:
    raise NotebookDataError("INSUFFICIENT_HISTORY: at least 50 API dates are required for this analysis.")

analysis = history[["price"]].rename(columns={"price": "Price"})
analysis["SMA_20"] = analysis["Price"].rolling(20).mean()
analysis["SMA_50"] = analysis["Price"].rolling(50).mean()
analysis["EMA_20"] = analysis["Price"].ewm(span=20, adjust=False).mean()
delta = analysis["Price"].diff()
gain = delta.clip(lower=0).rolling(14).mean()
loss = (-delta.clip(upper=0)).rolling(14).mean()
relative_strength = gain / loss.replace(0, np.nan)
analysis["RSI_14"] = 100 - (100 / (1 + relative_strength))
analysis["Return_Pct"] = analysis["Price"].pct_change() * 100

print(f"API record dates analyzed: {len(analysis)}")
print(f"Last API date: {analysis.index.max().date()}")
print(analysis.tail().to_string())"""

TECHNICAL_PLOT = """fig, (ax_price, ax_rsi) = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
ax_price.plot(analysis.index, analysis["Price"], label="Price", color="#111827", linewidth=2)
ax_price.plot(analysis.index, analysis["SMA_20"], label="20-date SMA", linewidth=1.5)
ax_price.plot(analysis.index, analysis["SMA_50"], label="50-date SMA", linewidth=1.5)
ax_price.set_ylabel(f"Price ({history['currency'].iloc[0]}/{history['unit'].iloc[0]})")
ax_price.set_title("Brent observations and moving averages by API timestamp")
ax_price.legend()

ax_rsi.plot(analysis.index, analysis["RSI_14"], color="#6d28d9", linewidth=1.5)
ax_rsi.axhline(70, color="#b91c1c", linestyle="--", linewidth=1)
ax_rsi.axhline(30, color="#237a57", linestyle="--", linewidth=1)
ax_rsi.set_ylabel("RSI (14 API dates)")
ax_rsi.set_xlabel("API record date (UTC)")
ax_rsi.set_ylim(0, 100)
plt.tight_layout()
plt.show()

last = analysis.dropna().iloc[-1]
regime = "above" if last["SMA_20"] > last["SMA_50"] else "at or below"
print(f"For the last API date, the 20-date SMA is {regime} the 50-date SMA.")
print(f"Sample return volatility: {analysis['Return_Pct'].std():.2f}% per observed API-date interval.")
print("These are descriptive sample statistics, not a forecast or recommendation.")"""


def needs_history(source: str) -> str:
    """Run a history-dependent cell only when the account returned history."""
    return "if not skip_without_history():\n" + indent(source, "    ")


def notebook(slug: str, title: str, cells: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.11"},
            "kaggle": {
                "id": f"kwaldman/{slug}",
                "title": title,
                "isInternetEnabled": True,
                "isGpuEnabled": False,
            },
            "oilpriceapi": {
                "sdkVersion": SDK_VERSION,
                "contractVersion": CONTRACT_VERSION,
                "productFactsUrl": "https://api.oilpriceapi.com/product-facts.json",
                "outputsCleared": True,
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


WAHA_INTRO = """# Permian Waha vs. Henry Hub Natural Gas Basis

This notebook compares API-timestamped Permian Waha (`NATURAL_GAS_WAHA`) and
Henry Hub (`NATURAL_GAS_USD`) records returned by OilPriceAPI and highlights
days when Waha trades at a deep discount or negative price relative to Henry Hub.
It is an educational analysis, not a trading signal or investment recommendation.

- SDK: `oilpriceapi[pandas]==1.17.0`
- Authentication: Kaggle Secrets label `OILPRICEAPI_KEY`
- Access: latest prices work on every plan. Historical prices need a paid plan or
  active trial; on other accounts the history request returns HTTP 402 and the
  notebook shows the latest-price context, the API's explanation, and the
  [pricing page](https://www.oilpriceapi.com/pricing?utm_source=kaggle&utm_medium=notebook&utm_campaign=history_gate).
- Video walkthrough: [Why Permian Waha gas prices go negative](https://youtu.be/BbjwmtOOnew)
- Guide: [Why Waha prices go negative](https://www.oilpriceapi.com/learn/permian-gas/why-waha-prices-go-negative)
- [Reviewed product facts](https://api.oilpriceapi.com/product-facts.json) (contract 2026-07-18)
- [Current API documentation](https://docs.oilpriceapi.com/api-reference/prices/latest)
- [Data usage policy](https://www.oilpriceapi.com/legal/data-usage)

Latest available values include API timestamps. Cadence, history depth, and access
vary by source, market hours, dataset, and account entitlement. Stored outputs are
cleared in the repository copy; every public result must show its execution time."""

WAHA_FETCH = """api_key = get_api_key()
with OilPriceAPI(api_key=api_key, timeout=30, max_retries=1, enable_telemetry=False) as client:
    waha_latest, waha_records, history_notice = fetch_symbol(client, "NATURAL_GAS_WAHA")
    hh_latest, hh_records, hh_notice = fetch_symbol(client, "NATURAL_GAS_USD")

history_notice = history_notice or hh_notice
HISTORY_AVAILABLE = history_notice is None
print_context([waha_latest, hh_latest], [waha_records, hh_records])
if history_notice:
    print()
    print(history_notice)"""

WAHA_ANALYSIS = """waha = history_frame(waha_records).rename(columns={"price": "Waha"})
hh = history_frame(hh_records).rename(columns={"price": "HenryHub"})

for label, frame in (("Waha", waha), ("HenryHub", hh)):
    if frame["currency"].nunique() != 1 or frame["unit"].nunique() != 1:
        raise NotebookDataError(f"MIXED_UNITS: {label} records cannot be compared safely.")

if waha["currency"].iloc[0] != hh["currency"].iloc[0] or waha["unit"].iloc[0] != hh["unit"].iloc[0]:
    raise NotebookDataError("INCOMPATIBLE_UNITS: Waha and Henry Hub require explicit conversion before comparison.")

basis = waha[["Waha"]].join(hh[["HenryHub"]], how="inner")
if basis.empty:
    raise NotebookDataError("EMPTY_RESPONSE: no aligned API dates were returned.")
basis["Waha_Basis"] = basis["Waha"] - basis["HenryHub"]
negative_days = int((basis["Waha"] < 0).sum())

print(f"Aligned API dates: {len(basis)}")
print(f"Negative Waha observation days in window: {negative_days}")
print(f"Last aligned API date: {basis.index.max().date()}")
print(basis.tail().to_string())"""

WAHA_PLOT = """fig, (ax_price, ax_basis) = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
ax_price.plot(basis.index, basis["HenryHub"], label="Henry Hub (NATURAL_GAS_USD)", linewidth=2)
ax_price.plot(basis.index, basis["Waha"], label="Waha (NATURAL_GAS_WAHA)", linewidth=2)
ax_price.axhline(0, color="#4b5563", linestyle="--", linewidth=1)
ax_price.set_ylabel(f"Price ({waha['currency'].iloc[0]}/{waha['unit'].iloc[0]})")
ax_price.set_title("Henry Hub vs. Waha natural gas by API timestamp")
ax_price.legend()

ax_basis.plot(basis.index, basis["Waha_Basis"], color="#b45309", linewidth=2)
ax_basis.axhline(0, color="#4b5563", linestyle="--", linewidth=1)
ax_basis.set_ylabel(f"Waha - Henry Hub ({waha['currency'].iloc[0]}/{waha['unit'].iloc[0]})")
ax_basis.set_xlabel("API record date (UTC)")
ax_basis.set_title("Observed Waha basis differential in the requested window")
plt.tight_layout()
plt.show()

summary = basis["Waha_Basis"].describe()[["count", "mean", "std", "min", "max"]]
print("Descriptive basis statistics for this execution:")
print(summary.to_string())"""

CRACK_INTRO = """# Crude-to-Diesel Crack Spread with Explicit Unit Conversion

This notebook compares API-timestamped WTI (`WTI_USD`) and Ultra-Low Sulfur Diesel /
Heating Oil (`HEATING_OIL_USD`) records returned by OilPriceAPI, explicitly converting
per-gallon product quotes to USD/barrel (x 42 US gallons/barrel) before calculating the
1:1 diesel crack spread. It is an educational analysis, not a trading signal or
investment recommendation.

- SDK: `oilpriceapi[pandas]==1.17.0`
- Authentication: Kaggle Secrets label `OILPRICEAPI_KEY`
- Access: latest prices work on every plan. Historical prices need a paid plan or
  active trial; on other accounts the history request returns HTTP 402 and the
  notebook shows the latest-price context, the API's explanation, and the
  [pricing page](https://www.oilpriceapi.com/pricing?utm_source=kaggle&utm_medium=notebook&utm_campaign=history_gate).
- Video walkthrough: [Python crack spread calculation](https://youtu.be/yZWoZxkzjkk)
- Server-calculated spreads with per-leg `benchmark_basis`: [API documentation](https://docs.oilpriceapi.com)
- [Reviewed product facts](https://api.oilpriceapi.com/product-facts.json) (contract 2026-07-18)
- [Data usage policy](https://www.oilpriceapi.com/legal/data-usage)

Latest available values include API timestamps. Cadence, history depth, and access
vary by source, market hours, dataset, and account entitlement. Stored outputs are
cleared in the repository copy; every public result must show its execution time."""

CRACK_FETCH = """api_key = get_api_key()
with OilPriceAPI(api_key=api_key, timeout=30, max_retries=1, enable_telemetry=False) as client:
    wti_latest, wti_records, history_notice = fetch_symbol(client, "WTI_USD")
    ho_latest, ho_records, ho_notice = fetch_symbol(client, "HEATING_OIL_USD")

history_notice = history_notice or ho_notice
HISTORY_AVAILABLE = history_notice is None
print_context([wti_latest, ho_latest], [wti_records, ho_records])
if history_notice:
    print()
    print(history_notice)"""

CRACK_ANALYSIS = """GALLONS_PER_BARREL = 42.0
wti = history_frame(wti_records).rename(columns={"price": "WTI_bbl"})
ho = history_frame(ho_records).rename(columns={"price": "ULSD_raw"})

for label, frame in (("WTI", wti), ("HeatingOil", ho)):
    if frame["currency"].nunique() != 1 or frame["unit"].nunique() != 1:
        raise NotebookDataError(f"MIXED_UNITS: {label} records cannot be compared safely.")

if wti["currency"].iloc[0] != ho["currency"].iloc[0]:
    raise NotebookDataError("INCOMPATIBLE_CURRENCY: explicit FX conversion is required.")

ho_unit = str(ho["unit"].iloc[0]).lower()
if ho_unit in {"gallon", "gal", "usd/gal"}:
    ho["ULSD_bbl"] = ho["ULSD_raw"] * GALLONS_PER_BARREL
    conversion_note = "Converted product from USD/gallon to USD/barrel (* 42)."
elif ho_unit in {"barrel", "bbl", "usd/bbl"}:
    ho["ULSD_bbl"] = ho["ULSD_raw"]
    conversion_note = "Product already reported in USD/barrel."
else:
    raise NotebookDataError(f"INCOMPATIBLE_UNITS: unsupported product unit {ho_unit!r}.")

crack = wti[["WTI_bbl"]].join(ho[["ULSD_bbl"]], how="inner")
if crack.empty:
    raise NotebookDataError("EMPTY_RESPONSE: no aligned API dates were returned.")
crack["Diesel_Crack_bbl"] = crack["ULSD_bbl"] - crack["WTI_bbl"]

print(conversion_note)
print(f"Aligned API dates: {len(crack)}")
print(f"Last aligned API date: {crack.index.max().date()}")
print(crack.tail().to_string())"""

CRACK_PLOT = """fig, (ax_price, ax_crack) = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
ax_price.plot(crack.index, crack["WTI_bbl"], label="WTI (USD/barrel)", linewidth=2)
ax_price.plot(crack.index, crack["ULSD_bbl"], label="Heating Oil / ULSD (USD/barrel)", linewidth=2)
ax_price.set_ylabel("Price (USD/barrel)")
ax_price.set_title("WTI vs. Heating Oil / ULSD (barrel-equivalent) by API timestamp")
ax_price.legend()

ax_crack.plot(crack.index, crack["Diesel_Crack_bbl"], color="#1d4ed8", linewidth=2)
ax_crack.axhline(0, color="#4b5563", linestyle="--", linewidth=1)
ax_crack.set_ylabel("1:1 Diesel Crack (USD/barrel)")
ax_crack.set_xlabel("API record date (UTC)")
ax_crack.set_title("Observed 1:1 crude-to-diesel crack spread in the requested window")
plt.tight_layout()
plt.show()

summary = crack["Diesel_Crack_bbl"].describe()[["count", "mean", "std", "min", "max"]]
print("Descriptive crack spread statistics for this execution:")
print(summary.to_string())"""


NOTEBOOKS = {
    "01_wti_brent_spread_analysis.ipynb": notebook(
        "oilpriceapi-wti-vs-brent",
        "WTI and Brent Spread Analysis with Source Context",
        [
            markdown("spread-intro", SPREAD_INTRO),
            markdown("spread-install-heading", "## Install and execution context"),
            code("spread-install", INSTALL_CELL),
            code("spread-imports", IMPORT_CELL),
            code("spread-support", SUPPORT_SOURCE),
            markdown("spread-recovery", RECOVERY_MARKDOWN),
            code("spread-recovery-tests", RECOVERY_ASSERTIONS),
            markdown("spread-fetch-heading", "## Fetch strict API-timestamped records"),
            code("spread-fetch-helpers", FETCH_HELPERS),
            code("spread-fetch", SPREAD_FETCH),
            markdown(
                "spread-analysis-heading", "## Align API dates and calculate the spread"
            ),
            code("spread-analysis", needs_history(SPREAD_ANALYSIS)),
            markdown(
                "spread-chart-heading",
                "## Visualize and summarize the requested sample",
            ),
            code("spread-plot", needs_history(SPREAD_PLOT)),
            markdown(
                "spread-resources",
                "## Sources and limitations\n\n"
                "The latest and history requests, execution time, API timestamp field, source, currency, and unit are shown above. "
                "See the [reviewed product facts](https://api.oilpriceapi.com/product-facts.json), "
                "[API docs](https://docs.oilpriceapi.com/), and "
                "[data usage policy](https://www.oilpriceapi.com/legal/data-usage).",
            ),
        ],
    ),
    "02_oil_price_technical_analysis.ipynb": notebook(
        "oil-price-technical-analysis",
        "API-Timestamped Brent Technical Indicators",
        [
            markdown("technical-intro", TECHNICAL_INTRO),
            markdown("technical-install-heading", "## Install and execution context"),
            code("technical-install", INSTALL_CELL),
            code("technical-imports", IMPORT_CELL),
            code("technical-support", SUPPORT_SOURCE),
            markdown("technical-recovery", RECOVERY_MARKDOWN),
            code("technical-recovery-tests", RECOVERY_ASSERTIONS),
            markdown(
                "technical-fetch-heading", "## Fetch strict API-timestamped records"
            ),
            code("technical-fetch-helpers", FETCH_HELPERS),
            code("technical-fetch", TECHNICAL_FETCH),
            markdown(
                "technical-analysis-heading", "## Calculate descriptive indicators"
            ),
            code("technical-analysis", needs_history(TECHNICAL_ANALYSIS)),
            markdown("technical-chart-heading", "## Visualize the requested sample"),
            code("technical-plot", needs_history(TECHNICAL_PLOT)),
            markdown(
                "technical-resources",
                "## Sources and limitations\n\n"
                "The request method, execution time, API timestamp field, source, currency, and unit are shown above. "
                "See the [reviewed product facts](https://api.oilpriceapi.com/product-facts.json), "
                "[API docs](https://docs.oilpriceapi.com/), and "
                "[data usage policy](https://www.oilpriceapi.com/legal/data-usage).",
            ),
        ],
    ),
    "03_waha_henry_hub_gas_basis.ipynb": notebook(
        "oilpriceapi-waha-henry-hub-gas-basis",
        "Permian Waha vs. Henry Hub Natural Gas Basis",
        [
            markdown("waha-intro", WAHA_INTRO),
            markdown("waha-install-heading", "## Install and execution context"),
            code("waha-install", INSTALL_CELL),
            code("waha-imports", IMPORT_CELL),
            code("waha-support", SUPPORT_SOURCE),
            markdown("waha-recovery", RECOVERY_MARKDOWN),
            code("waha-recovery-tests", RECOVERY_ASSERTIONS),
            markdown("waha-fetch-heading", "## Fetch strict API-timestamped records"),
            code("waha-fetch-helpers", FETCH_HELPERS),
            code("waha-fetch", WAHA_FETCH),
            markdown("waha-analysis-heading", "## Align by API date and calculate Waha basis"),
            code("waha-analysis", needs_history(WAHA_ANALYSIS)),
            markdown("waha-chart-heading", "## Visualize the requested sample"),
            code("waha-plot", needs_history(WAHA_PLOT)),
            markdown(
                "waha-resources",
                "## Sources and limitations\n\n"
                "The request method, execution time, API timestamp field, source, currency, and unit are shown above. "
                "See the [reviewed product facts](https://api.oilpriceapi.com/product-facts.json), "
                "[API docs](https://docs.oilpriceapi.com/), and "
                "[data usage policy](https://www.oilpriceapi.com/legal/data-usage).",
            ),
        ],
    ),
    "04_crude_to_diesel_crack_spread_context.ipynb": notebook(
        "oilpriceapi-crude-diesel-crack-spread",
        "Crude-to-Diesel Crack Spread with Explicit Unit Conversion",
        [
            markdown("crack-intro", CRACK_INTRO),
            markdown("crack-install-heading", "## Install and execution context"),
            code("crack-install", INSTALL_CELL),
            code("crack-imports", IMPORT_CELL),
            code("crack-support", SUPPORT_SOURCE),
            markdown("crack-recovery", RECOVERY_MARKDOWN),
            code("crack-recovery-tests", RECOVERY_ASSERTIONS),
            markdown("crack-fetch-heading", "## Fetch strict API-timestamped records"),
            code("crack-fetch-helpers", FETCH_HELPERS),
            code("crack-fetch", CRACK_FETCH),
            markdown("crack-analysis-heading", "## Convert units explicitly and calculate 1:1 diesel crack"),
            code("crack-analysis", needs_history(CRACK_ANALYSIS)),
            markdown("crack-chart-heading", "## Visualize the requested sample"),
            code("crack-plot", needs_history(CRACK_PLOT)),
            markdown(
                "crack-resources",
                "## Sources and limitations\n\n"
                "The request method, execution time, API timestamp field, source, currency, and unit are shown above. "
                "See the [reviewed product facts](https://api.oilpriceapi.com/product-facts.json), "
                "[API docs](https://docs.oilpriceapi.com/), and "
                "[data usage policy](https://www.oilpriceapi.com/legal/data-usage).",
            ),
        ],
    ),
}


def main() -> None:
    for filename, contents in NOTEBOOKS.items():
        destination = ROOT / filename
        destination.write_text(json.dumps(contents, indent=1, ensure_ascii=True) + "\n")
        print(f"generated {destination.name}")


if __name__ == "__main__":
    main()
