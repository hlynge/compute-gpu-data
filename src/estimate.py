"""
Panel Estimation: Energy Cost Pass-Through into Cloud Compute Prices.

Full robustness suite:
  1. Data quality diagnostics
  2. CAISO-only analysis (hourly electricity — the clean test)
  3. EU analysis with appropriate FE granularity
  4. Aggregation robustness (daily, weekly, monthly)
  5. Inference robustness (wild bootstrap, Driscoll-Kraay)
  6. Granger causality and stationarity
  7. Back-of-envelope calibration

Usage:
    uv run python -m src.estimate
"""

import logging
import math

import numpy as np
import pandas as pd
import pyfixest as pf

from src.config import DATA_PROCESSED

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# DATA LOADING
# ═══════════════════════════════════════════════════════════════════════════════

def load_hourly() -> pd.DataFrame:
    """Load hourly panel, drop stale rows, add derived columns."""
    panel = pd.read_parquet(DATA_PROCESSED / "panel.parquet")
    panel["unit"] = panel["region"] + "_" + panel["instance_type"]
    panel["year_month"] = panel["year"] * 100 + panel["month"]
    panel["quarter"] = panel["timestamp_utc"].dt.quarter
    panel["year_quarter"] = panel["year"] * 10 + panel["quarter"]

    # Log transforms
    panel["ln_spot"] = np.log(panel["spot_price_usd"].clip(lower=0.001))
    panel["ln_elec"] = np.log(panel["elec_price_local"].clip(lower=0.001))

    return panel


def load_agg(freq: str) -> pd.DataFrame:
    """Load an aggregated panel (daily/weekly/monthly)."""
    path = DATA_PROCESSED / f"panel_{freq}.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["ln_spot"] = np.log(df["spot_price_usd"].clip(lower=0.001))
    df["ln_elec"] = np.log(df["elec_price_local"].clip(lower=0.001))
    return df


# ═══════════════════════════════════════════════════════════════════════════════
# 1. DATA QUALITY DIAGNOSTICS
# ═══════════════════════════════════════════════════════════════════════════════

def diagnostics(panel: pd.DataFrame):
    """Print data quality summary."""
    print("=" * 80)
    print("1. DATA QUALITY DIAGNOSTICS")
    print("=" * 80)

    total = len(panel)
    stale = panel["stale"].sum()
    fresh = total - stale
    print(f"\nTotal hourly rows:  {total:>10,}")
    print(f"Fresh (real data):  {fresh:>10,} ({fresh/total*100:.1f}%)")
    print(f"Stale (forward-fill >48h): {stale:>10,} ({stale/total*100:.1f}%)")

    fresh_panel = panel[~panel["stale"]]
    print(f"\nFresh data date range: {fresh_panel.timestamp_utc.min().date()} to {fresh_panel.timestamp_utc.max().date()}")
    print("\nFresh observations by year:")
    print(fresh_panel.groupby("year").size().to_string())

    print("\nFresh obs with electricity price:")
    has_elec = fresh_panel.dropna(subset=["elec_price_local"])
    print(f"  {len(has_elec):,} / {len(fresh_panel):,} ({len(has_elec)/len(fresh_panel)*100:.1f}%)")
    for market, grp in has_elec.groupby("market"):
        print(f"  {market}: {len(grp):,}")

    # Aggregated panel sizes
    for freq in ["daily", "weekly", "monthly"]:
        agg = load_agg(freq)
        if not agg.empty:
            has_e = agg.dropna(subset=["elec_price_local"])
            print(f"\n{freq.capitalize()} panel: {len(agg)} rows ({len(has_e)} with electricity)")


# ═══════════════════════════════════════════════════════════════════════════════
# 2. CAISO-ONLY ANALYSIS (THE CLEAN TEST)
# ═══════════════════════════════════════════════════════════════════════════════

def caiso_analysis(panel: pd.DataFrame):
    """Thorough analysis of CAISO (hourly electricity data)."""
    print("\n" + "=" * 80)
    print("2. CAISO-ONLY ANALYSIS (hourly electricity — the clean test)")
    print("=" * 80)

    caiso = panel[(~panel["stale"]) & (panel["market"] == "CAISO")].copy()
    caiso = caiso.dropna(subset=["spot_price_usd", "elec_price_local"])
    print(f"\nSample: {len(caiso):,} obs, {caiso.instance_type.nunique()} instance types")
    print(f"Period: {caiso.timestamp_utc.min().date()} to {caiso.timestamp_utc.max().date()}")

    if len(caiso) < 100:
        print("  Insufficient data for CAISO analysis")
        return

    # 2a. Baseline with instance_type FE + year_month FE
    print("\n─── 2a. Baseline: unit + year_month FE ───")
    m = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month", data=caiso, vcov={"CRV1": "unit"})
    print(m.summary())

    # 2b. Add hour-of-day FE
    print("\n─── 2b. + hour_of_day FE ───")
    m = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month + hour_of_day", data=caiso, vcov={"CRV1": "unit"})
    print(m.summary())

    # 2c. Log-log
    print("\n─── 2c. Log-log (elasticity) ───")
    caiso_log = caiso.dropna(subset=["ln_spot", "ln_elec"])
    if len(caiso_log) > 100:
        m = pf.feols("ln_spot ~ ln_elec | unit + year_month", data=caiso_log, vcov={"CRV1": "unit"})
        print(m.summary())

    # 2d. Lagged electricity prices
    print("\n─── 2d. Lag structure ───")
    caiso = caiso.sort_values(["unit", "timestamp_utc"])
    for lag_h in [1, 6, 12, 24, 48, 168]:
        col = f"elec_lag_{lag_h}h"
        caiso[col] = caiso.groupby("unit")["elec_price_local"].shift(lag_h)

    for lag_h in [1, 6, 12, 24, 48, 168]:
        col = f"elec_lag_{lag_h}h"
        sub = caiso.dropna(subset=[col])
        if len(sub) < 100:
            continue
        m = pf.feols(f"spot_price_usd ~ {col} | unit + year_month", data=sub, vcov={"CRV1": "unit"})
        coef = m.coef().iloc[0]
        se = m.se().iloc[0]
        pval = m.pvalue().iloc[0]
        print(f"  Lag {lag_h:>3d}h: coef={coef:>10.6f}  se={se:>10.6f}  p={pval:.4f}")

    # 2e. First differences
    print("\n─── 2e. First-differenced ───")
    caiso["d_spot"] = caiso.groupby("unit")["spot_price_usd"].diff()
    caiso["d_elec"] = caiso.groupby("unit")["elec_price_local"].diff()
    fd = caiso.dropna(subset=["d_spot", "d_elec"])
    if len(fd) > 100:
        m = pf.feols("d_spot ~ d_elec | unit", data=fd, vcov={"CRV1": "unit"})
        print(m.summary())

    # 2f. Asymmetric pass-through
    print("\n─── 2f. Asymmetric pass-through ───")
    caiso["elec_up"] = caiso["d_elec"].clip(lower=0)
    caiso["elec_down"] = caiso["d_elec"].clip(upper=0)
    asym = caiso.dropna(subset=["d_spot", "elec_up", "elec_down"])
    if len(asym) > 100:
        m = pf.feols("d_spot ~ elec_up + elec_down | unit", data=asym, vcov={"CRV1": "unit"})
        print(m.summary())


# ═══════════════════════════════════════════════════════════════════════════════
# 3. EU ANALYSIS WITH COARSER FE
# ═══════════════════════════════════════════════════════════════════════════════

def eu_analysis(panel: pd.DataFrame):
    """EU markets with appropriate FE granularity for monthly electricity data."""
    print("\n" + "=" * 80)
    print("3. EU ANALYSIS (monthly electricity — coarser FE needed)")
    print("=" * 80)

    eu = panel[(~panel["stale"]) & (panel["market"].isin(["DE_LU", "IE_SEM"]))].copy()
    eu = eu.dropna(subset=["spot_price_usd", "elec_price_local"])
    print(f"\nSample: {len(eu):,} obs, {eu.unit.nunique()} units")
    print(f"Markets: {sorted(eu.market.unique())}")

    if len(eu) < 100:
        print("  Insufficient EU data")
        return

    # 3a. Unit FE only (no time FE — all temporal variation preserved)
    print("\n─── 3a. Unit FE only ───")
    m = pf.feols("spot_price_usd ~ elec_price_local | unit", data=eu, vcov={"CRV1": "unit"})
    print(m.summary())

    # 3b. Unit + year FE
    print("\n─── 3b. Unit + year FE ───")
    m = pf.feols("spot_price_usd ~ elec_price_local | unit + year", data=eu, vcov={"CRV1": "unit"})
    print(m.summary())

    # 3c. Unit + year_quarter FE
    print("\n─── 3c. Unit + year_quarter FE ───")
    m = pf.feols("spot_price_usd ~ elec_price_local | unit + year_quarter", data=eu, vcov={"CRV1": "unit"})
    print(m.summary())

    # 3d. Unit + year_month FE (known to be identified only from cross-market variation)
    print("\n─── 3d. Unit + year_month FE (weak identification) ───")
    m = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month", data=eu, vcov={"CRV1": "unit"})
    print(m.summary())

    # 3e. Log-log with unit FE only
    print("\n─── 3e. Log-log, unit FE only ───")
    eu_log = eu.dropna(subset=["ln_spot", "ln_elec"])
    if len(eu_log) > 100:
        m = pf.feols("ln_spot ~ ln_elec | unit", data=eu_log, vcov={"CRV1": "unit"})
        print(m.summary())


# ═══════════════════════════════════════════════════════════════════════════════
# 4. AGGREGATION ROBUSTNESS
# ═══════════════════════════════════════════════════════════════════════════════

def aggregation_robustness():
    """Run baseline regression at daily, weekly, and monthly frequency."""
    print("\n" + "=" * 80)
    print("4. AGGREGATION ROBUSTNESS")
    print("=" * 80)

    for freq in ["daily", "weekly", "monthly"]:
        agg = load_agg(freq)
        if agg.empty:
            print(f"\n  No {freq} data")
            continue

        est = agg.dropna(subset=["spot_price_usd", "elec_price_local"])
        if len(est) < 20:
            print(f"\n  {freq}: only {len(est)} obs, skipping")
            continue

        print(f"\n─── {freq.upper()} panel: {len(est)} obs, {est.unit.nunique()} units ───")

        # Levels
        m = pf.feols("spot_price_usd ~ elec_price_local | unit", data=est, vcov={"CRV1": "unit"})
        coef = m.coef().iloc[0]
        se = m.se().iloc[0]
        pval = m.pvalue().iloc[0]
        print(f"  Levels (unit FE):     coef={coef:>10.6f}  se={se:>10.6f}  p={pval:.4f}")

        # Log-log
        est_log = est.dropna(subset=["ln_spot", "ln_elec"])
        if len(est_log) > 20:
            m = pf.feols("ln_spot ~ ln_elec | unit", data=est_log, vcov={"CRV1": "unit"})
            coef = m.coef().iloc[0]
            se = m.se().iloc[0]
            pval = m.pvalue().iloc[0]
            print(f"  Log-log (unit FE):    coef={coef:>10.6f}  se={se:>10.6f}  p={pval:.4f}")

        # CAISO subset
        caiso = est[est["market"] == "CAISO"]
        if len(caiso) > 20:
            m = pf.feols("spot_price_usd ~ elec_price_local | unit", data=caiso, vcov={"CRV1": "unit"})
            coef = m.coef().iloc[0]
            se = m.se().iloc[0]
            pval = m.pvalue().iloc[0]
            print(f"  CAISO only (unit FE): coef={coef:>10.6f}  se={se:>10.6f}  p={pval:.4f}")


# ═══════════════════════════════════════════════════════════════════════════════
# 5. INFERENCE ROBUSTNESS
# ═══════════════════════════════════════════════════════════════════════════════

def inference_robustness(panel: pd.DataFrame):
    """Wild cluster bootstrap and alternative variance estimators."""
    print("\n" + "=" * 80)
    print("5. INFERENCE ROBUSTNESS")
    print("=" * 80)

    est = panel[(~panel["stale"])].dropna(subset=["spot_price_usd", "elec_price_local"]).copy()
    n_clusters = est["unit"].nunique()
    print(f"\nClusters (units): {n_clusters}")

    # 5a. Compare variance estimators
    print("\n─── 5a. Comparing variance estimators ───")
    m_crv1 = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month", data=est, vcov={"CRV1": "unit"})
    m_hetero = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month", data=est, vcov="hetero")
    m_iid = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month", data=est, vcov="iid")

    for label, m in [("IID", m_iid), ("Heteroskedasticity-robust", m_hetero), ("Cluster-robust (CRV1)", m_crv1)]:
        coef = m.coef().iloc[0]
        se = m.se().iloc[0]
        pval = m.pvalue().iloc[0]
        print(f"  {label:>30s}: coef={coef:.6f}  se={se:.6f}  p={pval:.4f}")

    # 5b. Wild cluster bootstrap
    print("\n─── 5b. Wild cluster bootstrap ───")
    try:
        m_boot = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month", data=est, vcov={"CRV1": "unit"})
        boot = m_boot.wildboottest(param="elec_price_local", cluster="unit", B=9999, seed=42)
        print(f"  Bootstrap p-value: {boot['Pr(>|t|)']:.4f}")
        print(f"  Bootstrap CI: [{boot['2.5%']:.6f}, {boot['97.5%']:.6f}]")
    except Exception as e:
        print(f"  Wild bootstrap failed: {e}")
        print("  (This is common with very few clusters or near-zero coefficients)")


# ═══════════════════════════════════════════════════════════════════════════════
# 6. GRANGER CAUSALITY AND STATIONARITY
# ═══════════════════════════════════════════════════════════════════════════════

def time_series_tests(panel: pd.DataFrame):
    """Stationarity and Granger causality tests (CAISO only)."""
    print("\n" + "=" * 80)
    print("6. TIME-SERIES TESTS (CAISO, hourly)")
    print("=" * 80)

    caiso = panel[(~panel["stale"]) & (panel["market"] == "CAISO")].copy()
    caiso = caiso.dropna(subset=["spot_price_usd", "elec_price_local"])

    if len(caiso) < 200:
        print("  Insufficient CAISO data for time-series tests")
        return

    from statsmodels.tsa.stattools import adfuller, grangercausalitytests

    # 6a. ADF tests per unit
    print("\n─── 6a. ADF stationarity tests ───")
    for unit in sorted(caiso["unit"].unique()):
        sub = caiso[caiso["unit"] == unit].sort_values("timestamp_utc")
        if len(sub) < 100:
            continue
        # Test spot price (use first 10000 obs to avoid slowness)
        spot_series = sub["spot_price_usd"].values[:10000]
        elec_series = sub["elec_price_local"].values[:10000]

        adf_spot = adfuller(spot_series, maxlag=24, autolag="AIC")
        adf_elec = adfuller(elec_series, maxlag=24, autolag="AIC")
        print(f"  {unit}:")
        print(f"    Spot:  ADF={adf_spot[0]:.3f}  p={adf_spot[1]:.4f}  {'stationary' if adf_spot[1] < 0.05 else 'NON-STATIONARY'}")
        print(f"    Elec:  ADF={adf_elec[0]:.3f}  p={adf_elec[1]:.4f}  {'stationary' if adf_elec[1] < 0.05 else 'NON-STATIONARY'}")

    # 6b. Granger causality (pooled CAISO, daily aggregation to reduce noise)
    print("\n─── 6b. Granger causality (elec → spot, daily CAISO) ───")
    daily_caiso = (
        caiso.groupby(["unit", pd.Grouper(key="timestamp_utc", freq="1D")])
        .agg(spot=("spot_price_usd", "mean"), elec=("elec_price_local", "mean"))
        .dropna()
        .reset_index()
    )

    for unit in sorted(daily_caiso["unit"].unique()):
        sub = daily_caiso[daily_caiso["unit"] == unit][["spot", "elec"]].dropna()
        if len(sub) < 50:
            continue
        print(f"\n  {unit} ({len(sub)} daily obs):")
        try:
            results = grangercausalitytests(sub.values, maxlag=7, verbose=False)
            for lag in [1, 3, 7]:
                if lag in results:
                    f_pval = results[lag][0]["ssr_ftest"][1]
                    print(f"    Lag {lag}d: F-test p={f_pval:.4f}  {'*' if f_pval < 0.05 else ''}")
        except Exception as e:
            print(f"    Granger test failed: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# 7. BACK-OF-ENVELOPE CALIBRATION
# ═══════════════════════════════════════════════════════════════════════════════

def calibration(panel: pd.DataFrame):
    """Compare estimated coefficients to engineering benchmarks."""
    print("\n" + "=" * 80)
    print("7. BACK-OF-ENVELOPE CALIBRATION")
    print("=" * 80)

    # Engineering parameters
    gpu_power = {
        "p3.2xlarge": 0.300,     # V100: ~300W
        "p3.8xlarge": 1.200,     # 4× V100
        "p4d.24xlarge": 3.200,   # 8× A100 (~400W each)
        "g5.xlarge": 0.300,      # A10G: ~300W
        "g5.2xlarge": 0.300,     # A10G: ~300W
    }
    pue = 1.2  # Typical hyperscaler PUE

    print("\nIf AWS fully passes through electricity costs:")
    print(f"  PUE assumption: {pue}")
    print(f"  Expected coefficient = GPU_power_kW × PUE × (1 MWh / 1000 kWh)")
    print()
    for itype, kw in gpu_power.items():
        expected = kw * pue / 1000  # $/hr per $/MWh
        print(f"  {itype:20s}: {kw:.3f} kW → expected coef = {expected:.6f} $/hr per $/MWh")

    # Get actual estimated coefficient (CAISO, fresh data)
    est = panel[(~panel["stale"]) & (panel["market"] == "CAISO")].dropna(
        subset=["spot_price_usd", "elec_price_local"]
    )
    if len(est) > 100:
        m = pf.feols("spot_price_usd ~ elec_price_local | unit + year_month", data=est, vcov={"CRV1": "unit"})
        actual = m.coef().iloc[0]
        se = m.se().iloc[0]
        ci_lo = actual - 1.96 * se
        ci_hi = actual + 1.96 * se

        print(f"\nActual estimated coefficient (CAISO): {actual:.6f}")
        print(f"  95% CI: [{ci_lo:.6f}, {ci_hi:.6f}]")

        # Can we rule out full pass-through for each instance type?
        print("\nCan we reject full pass-through (H0: coef = expected)?")
        for itype, kw in gpu_power.items():
            expected = kw * pue / 1000
            # The panel pools instance types, so compare to average expected
            if expected > ci_hi or expected < ci_lo:
                print(f"  {itype:20s}: expected={expected:.6f}  → REJECTED at 95% (outside CI)")
            else:
                print(f"  {itype:20s}: expected={expected:.6f}  → cannot reject (inside CI)")

        avg_expected = np.mean(list(gpu_power.values())) * pue / 1000
        print(f"\n  Average expected coefficient: {avg_expected:.6f}")
        if avg_expected > ci_hi:
            print(f"  → Full pass-through REJECTED: estimated upper bound ({ci_hi:.6f}) < expected ({avg_expected:.6f})")
        elif avg_expected < ci_lo:
            print(f"  → Result ABOVE full pass-through (unexpected)")
        else:
            print(f"  → Cannot reject full pass-through at 95%")


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    panel = load_hourly()

    diagnostics(panel)
    caiso_analysis(panel)
    eu_analysis(panel)
    aggregation_robustness()
    inference_robustness(panel)

    # Install statsmodels for time-series tests
    try:
        time_series_tests(panel)
    except ImportError:
        print("\n  statsmodels not installed — skipping time-series tests")
        print("  Run: uv add statsmodels")

    calibration(panel)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
