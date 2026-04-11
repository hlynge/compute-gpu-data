"""
Vast.ai GPU Marketplace Collector.

Snapshots all available GPU offers from the Vast.ai marketplace API.
No authentication required.

Each offer includes host geolocation, GPU type, price, and reliability metrics.
This is the key dataset for testing pass-through in a competitive marketplace.

Usage:
    uv run python -m src.collectors.vastai
"""

import logging
from datetime import datetime, timezone

import pandas as pd
import requests

from src.config import DATA_RAW

logger = logging.getLogger(__name__)
OUTPUT_DIR = DATA_RAW / "vastai"

API_URL = "https://cloud.vast.ai/api/v0/bundles/"

# Map country/region to electricity market
# US states need ISOs; other countries use national markets
US_STATE_TO_ISO = {
    "CA": "CAISO", "OR": "CAISO", "WA": "CAISO",
    "TX": "ERCOT",
    "VA": "PJM", "MD": "PJM", "PA": "PJM", "NJ": "PJM", "OH": "PJM",
    "DE": "PJM", "WV": "PJM", "DC": "PJM", "NC": "PJM",
    "IL": "MISO", "IN": "MISO", "MI": "MISO", "WI": "MISO",
    "MN": "MISO", "IA": "MISO", "MO": "MISO", "AR": "MISO",
    "NY": "NYISO", "CT": "ISONE", "MA": "ISONE", "NH": "ISONE",
    "GA": "SOCO", "FL": "SOCO", "AL": "SOCO",
    "CO": "WAPA", "UT": "WAPA", "AZ": "WAPA", "NV": "CAISO",
}

COUNTRY_TO_MARKET = {
    "US": None,  # Handled by state lookup
    "CA": "CA_ON",  # Canada → Ontario
    "DE": "DE_LU",
    "NL": "NL",
    "GB": "GB",
    "FR": "FR",
    "IE": "IE_SEM",
    "SE": "SE",
    "NO": "NO",
    "FI": "FI",
    "DK": "DK",
    "AT": "AT",
    "CH": "CH",
    "JP": "JEPX",
    "KR": "KR",
    "SG": "SGP",
    "AU": "AU",
    "IN": "IN",
    "BR": "BR",
    "TW": "TW",
    "HK": "HK",
    "CZ": "CZ",
    "PL": "PL",
    "RO": "RO",
    "BG": "BG",
    "IS": "IS",
}

# GPU types we care about for comparability with hyperscalers
TARGET_GPUS = {
    "RTX 4090", "RTX 3090", "RTX 3090 Ti", "RTX 3080", "RTX 3080 Ti",
    "A100", "A100 SXM", "A100 PCIe", "A100_SXM4",
    "H100", "H100 SXM", "H100 PCIe", "H100_SXM5",
    "A10", "A10G",
    "A6000", "RTX A6000",
    "V100", "V100 SXM2",
    "L40", "L40S",
    "T4",
}


def _extract_country(geolocation: str) -> str | None:
    """Extract country code from Vast.ai geolocation string like 'Washington, US'."""
    if not geolocation:
        return None
    parts = geolocation.split(",")
    if len(parts) >= 2:
        return parts[-1].strip().upper()
    return None


def _extract_us_state(geolocation: str) -> str | None:
    """Extract US state from geolocation string like 'Washington, US' or 'California, US'."""
    if not geolocation:
        return None
    parts = geolocation.split(",")
    if len(parts) >= 2:
        location = parts[0].strip()
        # Map common state names to abbreviations
        state_map = {
            "Washington": "WA", "California": "CA", "Oregon": "OR",
            "Texas": "TX", "Virginia": "VA", "New York": "NY",
            "Illinois": "IL", "Georgia": "GA", "Florida": "FL",
            "Ohio": "OH", "Pennsylvania": "PA", "New Jersey": "NJ",
            "Michigan": "MI", "Colorado": "CO", "Arizona": "AZ",
            "Nevada": "NV", "Utah": "UT", "Minnesota": "MN",
            "Wisconsin": "WI", "Iowa": "IA", "Missouri": "MO",
            "North Carolina": "NC", "Maryland": "MD", "Massachusetts": "MA",
            "Connecticut": "CT", "Indiana": "IN",
        }
        # Try direct state name match
        if location in state_map:
            return state_map[location]
        # Try 2-letter abbreviation
        if len(location) == 2 and location.upper().isalpha():
            return location.upper()
    return None


def _map_to_elec_market(country: str, geolocation: str) -> str | None:
    """Map a Vast.ai host location to an electricity market."""
    if not country or not isinstance(country, str):
        return None

    country = country.upper().strip()

    if country == "US" and geolocation:
        state = _extract_us_state(geolocation)
        if state:
            return US_STATE_TO_ISO.get(state)
        return None

    return COUNTRY_TO_MARKET.get(country)


def collect_snapshot() -> pd.DataFrame:
    """Take a single snapshot of all Vast.ai GPU offers."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    snapshot_time = datetime.now(timezone.utc)

    logger.info("Fetching Vast.ai marketplace offers...")

    try:
        resp = requests.get(API_URL, timeout=60)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        logger.error(f"Vast.ai API request failed: {e}")
        return pd.DataFrame()

    offers = data.get("offers", [])
    if not offers:
        logger.warning("No offers returned from Vast.ai API")
        return pd.DataFrame()

    logger.info(f"  Raw offers: {len(offers)}")

    rows = []
    for offer in offers:
        gpu_name = offer.get("gpu_name", "")

        rows.append({
            "snapshot_utc": snapshot_time,
            "provider": "Vast.ai",
            "offer_id": offer.get("id"),
            "gpu_name": gpu_name,
            "num_gpus": offer.get("num_gpus"),
            "gpu_ram_gb": offer.get("gpu_ram", 0) / 1024 if offer.get("gpu_ram") else None,
            "price_per_gpu_hr": (
                offer.get("dph_total", 0) / max(offer.get("num_gpus", 1), 1)
            ),
            "price_total_hr": offer.get("dph_total"),
            "min_bid": offer.get("min_bid"),
            "country": _extract_country(offer.get("geolocation", "")),
            "geolocation": offer.get("geolocation", ""),
            "reliability": offer.get("reliability", 0),
            "inet_down_mbps": offer.get("inet_down", 0),
            "dlperf": offer.get("dlperf"),  # Deep learning performance score
            "is_target_gpu": gpu_name in TARGET_GPUS,
        })

    df = pd.DataFrame(rows)
    df["elec_market"] = df.apply(
        lambda r: _map_to_elec_market(r["country"], r["geolocation"]), axis=1
    )

    # Save snapshot
    date_str = snapshot_time.strftime("%Y-%m-%d")
    snapshot_path = OUTPUT_DIR / f"snapshot_{date_str}.parquet"
    df.to_parquet(snapshot_path, index=False)

    target = df[df["is_target_gpu"]]
    mapped = target[target["elec_market"].notna()]
    logger.info(
        f"  Snapshot saved: {len(df)} total offers, "
        f"{len(target)} target GPUs, {len(mapped)} with elec market mapping"
    )

    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    df = collect_snapshot()
    if not df.empty:
        print(f"\nGPU distribution:")
        target = df[df["is_target_gpu"]]
        print(target.groupby("gpu_name")["price_per_gpu_hr"].agg(
            ["count", "mean", "min", "max"]
        ).round(4).to_string())
        print(f"\nCountry distribution (target GPUs):")
        print(target["country"].value_counts().head(15).to_string())
        print(f"\nElectricity market mapping rate: {target.elec_market.notna().mean():.1%}")
