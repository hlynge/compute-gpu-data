"""
Panel Construction & Merge.

Loads all raw data from collectors, merges into a single analysis-ready panel
at the region x instance_type x hour level.

Output: data/processed/panel.parquet

Usage:
    uv run python -m src.merge
"""

import logging

import pandas as pd

from src.config import (
    DATA_RAW, DATA_PROCESSED, REGION_TO_MARKET, INSTANCE_LAUNCH_DATES,
)

logger = logging.getLogger(__name__)


def load_aws_spot() -> pd.DataFrame:
    """Load and aggregate AWS spot prices to hourly."""
    path = DATA_RAW / "aws_spot" / "all_regions.parquet"
    if not path.exists():
        logger.warning(f"AWS spot data not found at {path}")
        return pd.DataFrame()

    df = pd.read_parquet(path)
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)

    # Aggregate to hourly mean per region x instance_type
    df = df.set_index("timestamp_utc")
    hourly = (
        df.groupby(["region", "instance_type"])
        .resample("1h")["spot_price_usd"]
        .mean()
        .reset_index()
    )
    # Forward-fill within groups (spot prices are quoted as "valid until changed")
    hourly = hourly.sort_values(["region", "instance_type", "timestamp_utc"])
    hourly["spot_price_usd"] = hourly.groupby(
        ["region", "instance_type"]
    )["spot_price_usd"].ffill()

    return hourly


def load_electricity() -> pd.DataFrame:
    """Load all electricity market data into a single frame."""
    frames = []

    # ENTSO-E
    entsoe_path = DATA_RAW / "entsoe" / "all_zones.parquet"
    if entsoe_path.exists():
        df = pd.read_parquet(entsoe_path)
        df = df.rename(columns={"price_eur_mwh": "elec_price_local"})
        df["elec_currency"] = "EUR"
        frames.append(df)

    # PJM
    pjm_path = DATA_RAW / "pjm" / "pjm_hourly.parquet"
    if pjm_path.exists():
        df = pd.read_parquet(pjm_path)
        df = df.rename(columns={"price_usd_mwh": "elec_price_local"})
        df["elec_currency"] = "USD"
        frames.append(df)

    # CAISO
    caiso_path = DATA_RAW / "caiso" / "caiso_hourly.parquet"
    if caiso_path.exists():
        df = pd.read_parquet(caiso_path)
        df = df.rename(columns={"price_usd_mwh": "elec_price_local"})
        df["elec_currency"] = "USD"
        frames.append(df)

    # JEPX
    jepx_path = DATA_RAW / "jepx" / "jepx_hourly.parquet"
    if jepx_path.exists():
        df = pd.read_parquet(jepx_path)
        df = df.rename(columns={"price_jpy_mwh": "elec_price_local"})
        df["elec_currency"] = "JPY"
        frames.append(df)

    if not frames:
        return pd.DataFrame()

    combined = pd.concat(frames, ignore_index=True)
    combined["timestamp_utc"] = pd.to_datetime(combined["timestamp_utc"], utc=True)
    return combined


def load_gas() -> pd.DataFrame:
    """Load Henry Hub gas prices."""
    path = DATA_RAW / "eia" / "henry_hub.parquet"
    if not path.exists():
        logger.warning(f"Henry Hub data not found at {path}")
        return pd.DataFrame()

    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"])
    return df


def build_panel() -> pd.DataFrame:
    """Construct the full panel dataset."""
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

    spot = load_aws_spot()
    elec = load_electricity()
    gas = load_gas()

    if spot.empty:
        logger.error("No AWS spot data — cannot build panel")
        return pd.DataFrame()

    # Map AWS regions to electricity markets
    spot["market"] = spot["region"].map(REGION_TO_MARKET)

    # Merge electricity prices
    # Some markets have hourly data (CAISO), others monthly (Ember/ENTSO-E).
    # Strategy: for each market, detect resolution and merge accordingly.
    if not elec.empty:
        elec = elec.sort_values(["market", "timestamp_utc"])
        spot = spot.sort_values(["market", "timestamp_utc"])

        merged_frames = []
        for market in spot["market"].unique():
            spot_market = spot[spot["market"] == market].copy()
            elec_market = elec[elec["market"] == market].copy()

            if elec_market.empty:
                spot_market["elec_price_local"] = None
                spot_market["elec_currency"] = None
                merged_frames.append(spot_market)
                continue

            # Detect resolution: if median gap between timestamps > 1 day, it's monthly
            if len(elec_market) > 1:
                gaps = elec_market["timestamp_utc"].diff().median()
                is_monthly = gaps > pd.Timedelta(days=1)
            else:
                is_monthly = True

            if is_monthly:
                # Forward-fill monthly prices onto hourly spot data
                merged = pd.merge_asof(
                    spot_market.sort_values("timestamp_utc"),
                    elec_market[["timestamp_utc", "elec_price_local", "elec_currency"]].sort_values("timestamp_utc"),
                    on="timestamp_utc",
                    direction="backward",
                )
                logger.info(f"  {market}: merged monthly electricity (merge_asof)")
            else:
                # Exact hourly merge
                merged = spot_market.merge(
                    elec_market[["timestamp_utc", "elec_price_local", "elec_currency"]],
                    on="timestamp_utc",
                    how="left",
                )
                logger.info(f"  {market}: merged hourly electricity (exact)")

            merged_frames.append(merged)

        panel = pd.concat(merged_frames, ignore_index=True)
    else:
        panel = spot.copy()
        panel["elec_price_local"] = None
        panel["elec_currency"] = None

    # Compute lagged electricity prices
    if "elec_price_local" in panel.columns:
        panel = panel.sort_values(["region", "instance_type", "timestamp_utc"])
        for lag_hours, col_name in [(24, "elec_price_lag_24h"), (168, "elec_price_lag_7d")]:
            panel[col_name] = panel.groupby(
                ["region", "instance_type"]
            )["elec_price_local"].shift(lag_hours)

    # Merge gas prices (daily -> broadcast to hourly)
    if not gas.empty:
        panel["date"] = panel["timestamp_utc"].dt.date
        gas["date"] = gas["date"].dt.date
        panel = panel.merge(gas, on="date", how="left")
        panel = panel.drop(columns=["date"])

    # Add time features
    panel["hour_of_day"] = panel["timestamp_utc"].dt.hour
    panel["day_of_week"] = panel["timestamp_utc"].dt.dayofweek
    panel["month"] = panel["timestamp_utc"].dt.month
    panel["year"] = panel["timestamp_utc"].dt.year

    # Flag instance launch dates
    launch_dates = {k: pd.Timestamp(v, tz="UTC") for k, v in INSTANCE_LAUNCH_DATES.items()}
    panel["instance_launched"] = panel.apply(
        lambda r: r["timestamp_utc"] >= launch_dates.get(
            r["instance_type"], pd.Timestamp.min.tz_localize("UTC")
        ),
        axis=1,
    )

    # Sort
    panel = panel.sort_values(["region", "instance_type", "timestamp_utc"]).reset_index(drop=True)

    # ── Flag stale forward-fill ──
    # Merge raw observation timestamps to measure hours since last real data point
    raw_path = DATA_RAW / "aws_spot" / "all_regions.parquet"
    if raw_path.exists():
        raw = pd.read_parquet(raw_path)
        raw["timestamp_utc"] = pd.to_datetime(raw["timestamp_utc"], utc=True)
        raw["unit"] = raw["region"] + "_" + raw["instance_type"]

        # For each unit, find the last raw observation before each panel hour
        panel["unit"] = panel["region"] + "_" + panel["instance_type"]

        # Get the set of (unit, date) combos that have real observations
        raw["obs_date"] = raw["timestamp_utc"].dt.date
        obs_dates = raw.groupby("unit")["obs_date"].apply(set).to_dict()

        # Flag: does this panel row's date have a real observation for this unit?
        panel["obs_date"] = panel["timestamp_utc"].dt.date
        panel["has_real_obs"] = panel.apply(
            lambda r: r["obs_date"] in obs_dates.get(r["unit"], set()), axis=1
        )

        # Compute days since last real observation per unit
        panel["days_since_obs"] = None
        for unit in panel["unit"].unique():
            mask = panel["unit"] == unit
            unit_panel = panel.loc[mask].copy()
            unit_dates = sorted(obs_dates.get(unit, set()))
            if not unit_dates:
                continue
            obs_ts = pd.Series(pd.to_datetime(list(unit_dates)))
            # For each row, find days since nearest preceding observation
            panel_dates = pd.to_datetime(unit_panel["obs_date"])
            idx = obs_ts.searchsorted(panel_dates, side="right") - 1
            idx = idx.clip(0, len(obs_ts) - 1)
            days_gap = (panel_dates.values - obs_ts.values[idx]).astype("timedelta64[D]").astype(float)
            panel.loc[mask, "days_since_obs"] = days_gap

        panel["days_since_obs"] = pd.to_numeric(panel["days_since_obs"], errors="coerce")
        panel["stale"] = panel["days_since_obs"] > 2  # >48h since real observation
        stale_count = panel["stale"].sum()
        logger.info(f"Forward-fill flagging: {stale_count:,} stale rows ({stale_count/len(panel)*100:.1f}%)")
        panel = panel.drop(columns=["obs_date", "unit"])
    else:
        panel["has_real_obs"] = True
        panel["days_since_obs"] = 0
        panel["stale"] = False

    # Save hourly panel
    output_path = DATA_PROCESSED / "panel.parquet"
    panel.to_parquet(output_path, index=False)
    logger.info(
        f"Hourly panel: {len(panel)} rows, "
        f"{panel['region'].nunique()} regions, "
        f"{panel['instance_type'].nunique()} instance types"
    )

    # ── Build aggregated panels ──
    panel["unit"] = panel["region"] + "_" + panel["instance_type"]

    # Daily panel (only days with real observations)
    daily = _aggregate_panel(panel[~panel["stale"]], "1D", "daily")
    if not daily.empty:
        daily.to_parquet(DATA_PROCESSED / "panel_daily.parquet", index=False)
        logger.info(f"Daily panel: {len(daily)} rows")

    # Weekly panel
    weekly = _aggregate_panel(panel[~panel["stale"]], "1W", "weekly")
    if not weekly.empty:
        weekly.to_parquet(DATA_PROCESSED / "panel_weekly.parquet", index=False)
        logger.info(f"Weekly panel: {len(weekly)} rows")

    # Monthly panel
    monthly = _aggregate_panel(panel[~panel["stale"]], "1ME", "monthly")
    if not monthly.empty:
        monthly.to_parquet(DATA_PROCESSED / "panel_monthly.parquet", index=False)
        logger.info(f"Monthly panel: {len(monthly)} rows")

    return panel


def _aggregate_panel(panel: pd.DataFrame, freq: str, label: str) -> pd.DataFrame:
    """Aggregate hourly panel to a coarser frequency."""
    if panel.empty:
        return pd.DataFrame()

    agg = (
        panel.groupby(["region", "instance_type", "market"])
        .resample(freq, on="timestamp_utc")
        .agg(
            spot_price_usd=("spot_price_usd", "mean"),
            elec_price_local=("elec_price_local", "mean"),
            henry_hub_usd_mmbtu=("henry_hub_usd_mmbtu", "mean"),
            n_hours=("spot_price_usd", "count"),
        )
        .reset_index()
    )
    agg["unit"] = agg["region"] + "_" + agg["instance_type"]
    agg["year"] = agg["timestamp_utc"].dt.year
    agg["month"] = agg["timestamp_utc"].dt.month
    agg["quarter"] = agg["timestamp_utc"].dt.quarter
    agg["year_month"] = agg["year"] * 100 + agg["month"]
    agg["year_quarter"] = agg["year"] * 10 + agg["quarter"]

    return agg


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build_panel()
