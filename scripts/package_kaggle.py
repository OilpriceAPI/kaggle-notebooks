#!/usr/bin/env python3
"""Build Kaggle CLI upload directories without committing generated copies."""

from __future__ import annotations

import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "kaggle"
PACKAGES = {
    "oilpriceapi-wti-vs-brent": {
        "notebook": "01_wti_brent_spread_analysis.ipynb",
        "title": "WTI and Brent Spread Analysis with Source Context",
    },
    "oil-price-technical-analysis": {
        "notebook": "02_oil_price_technical_analysis.ipynb",
        "title": "API-Timestamped Brent Technical Indicators",
    },
    "oilpriceapi-waha-henry-hub-gas-basis": {
        "notebook": "03_waha_henry_hub_gas_basis.ipynb",
        "title": "Permian Waha vs. Henry Hub Natural Gas Basis",
    },
    "oilpriceapi-crude-diesel-crack-spread": {
        "notebook": "04_crude_to_diesel_crack_spread_context.ipynb",
        "title": "Crude-to-Diesel Crack Spread with Explicit Unit Conversion",
    },
}


def main() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    for slug, package in PACKAGES.items():
        destination = DIST / slug
        destination.mkdir(parents=True)
        notebook = package["notebook"]
        shutil.copy2(ROOT / notebook, destination / notebook)
        metadata = {
            "id": f"kwaldman/{slug}",
            "title": package["title"],
            "code_file": notebook,
            "language": "python",
            "kernel_type": "notebook",
            "is_private": False,
            "enable_gpu": False,
            "enable_internet": True,
            "dataset_sources": [],
            "competition_sources": [],
            "kernel_sources": [],
        }
        (destination / "kernel-metadata.json").write_text(
            json.dumps(metadata, indent=2, sort_keys=True) + "\n"
        )
        print(f"packaged {metadata['id']}")


if __name__ == "__main__":
    main()
