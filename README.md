# OilPriceAPI Kaggle Notebooks

Reproducible, source-aware OilPriceAPI analysis notebooks. Repository copies contain no stored outputs, API keys, account responses, or customer data.

Product and access claims are governed by the [versioned OilPriceAPI product-facts contract](https://api.oilpriceapi.com/product-facts.json), reviewed 2026-07-18. Latest available values include API timestamps; cadence, history depth, and access vary by source, market hours, dataset, and account entitlement.

## Notebooks

### WTI and Brent Spread Analysis

- Repository: [01_wti_brent_spread_analysis.ipynb](01_wti_brent_spread_analysis.ipynb)
- Kaggle URL: https://www.kaggle.com/code/kwaldman/oilpriceapi-wti-vs-brent
- Method: strict latest and history GET requests, API-record-date alignment, and descriptive spread statistics

### API-Timestamped Brent Technical Indicators

- Repository: [02_oil_price_technical_analysis.ipynb](02_oil_price_technical_analysis.ipynb)
- Kaggle URL: https://www.kaggle.com/code/kwaldman/oil-price-technical-analysis
- Method: strict latest and history GET requests plus descriptive SMA, EMA, RSI, and return-volatility calculations

### Permian Waha vs. Henry Hub Natural Gas Basis

- Repository: [03_waha_henry_hub_gas_basis.ipynb](03_waha_henry_hub_gas_basis.ipynb)
- Kaggle slug: `kwaldman/oilpriceapi-waha-henry-hub-gas-basis`
- Method: strict latest and history GET requests comparing `NATURAL_GAS_WAHA` and `NATURAL_GAS_USD`, aligned by API observation date with negative-price day counts and descriptive basis statistics

### Crude-to-Diesel Crack Spread with Explicit Unit Conversion

- Repository: [04_crude_to_diesel_crack_spread_context.ipynb](04_crude_to_diesel_crack_spread_context.ipynb)
- Kaggle slug: `kwaldman/oilpriceapi-crude-diesel-crack-spread`
- Method: strict latest and history GET requests aligning `WTI_USD` (USD/barrel) and `HEATING_OIL_USD` (explicitly converted from USD/gallon x 42 to USD/barrel) to compute the observed 1:1 diesel crack spread

Both public Kaggle URLs currently require a republish receipt for this repository revision. Do not treat their displayed output as current unless the notebook shows its execution time and API timestamp fields.

## Runtime Contract

- Python package: `oilpriceapi[pandas]==1.17.0`
- Secret label: `OILPRICEAPI_KEY` through Kaggle Add-ons > Secrets
- First request: `GET /v1/prices/latest?by_code=BRENT_CRUDE_USD`
- History request: `GET /v1/prices/historical` with explicit dates and `interval=daily`
- Access: from 2026-11-16 12:00 UTC the history endpoints return HTTP 402 `UPGRADE_REQUIRED` for accounts without a paid plan or active trial (OilpriceAPI/oilpriceapi-api#10744). The notebooks then print the latest-price context, the API's explanation and the pricing link, and skip the historical sections instead of failing.
- Recovery: missing secret, 401, 403, 429, timeout, empty response, and malformed response fail closed with a next action

The notebooks preserve symbol, numeric value, currency, unit, source, the exact API timestamp field used, freshness when returned, requested range, method, and execution time. They do not default missing units, currencies, sources, timestamps, or values.

## Validate Locally

```bash
python3 -m pip install "oilpriceapi[pandas]==1.17.0" matplotlib seaborn
python3 scripts/generate_notebooks.py
./scripts/scan-secrets.sh
python3 -m unittest discover -s tests -v
python3 scripts/package_kaggle.py
```

The unit suite executes the exact committed notebook cells against deterministic production-shaped fixtures. A public Kaggle publish additionally requires a private Kaggle credential and an attached non-customer OilPriceAPI secret; neither belongs in this repository.

For the one-command release gate, Kaggle CLI packaging steps, public-result
review, and credential/metadata rules, see
[Kaggle Notebook Release Practices](KAGGLE_BEST_PRACTICES.md).

## Sources

- [Product facts](https://api.oilpriceapi.com/product-facts.json)
- [API reference](https://docs.oilpriceapi.com/api-reference/prices/latest)
- [Python SDK](https://pypi.org/project/oilpriceapi/1.17.0/)
- [Data usage policy](https://www.oilpriceapi.com/legal/data-usage)
- [Service status](https://status.oilpriceapi.com)
