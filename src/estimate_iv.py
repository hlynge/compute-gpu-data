"""
IV/2SLS Estimation: Gas prices as instrument for electricity prices.

Instrument: Henry Hub natural gas spot price
Endogenous: Regional electricity price
Outcome: GPU spot price

Logic: Gas price shocks are exogenous to GPU compute demand but directly
affect electricity generation costs (especially in gas-heavy grids like CAISO).

Usage:
    uv run python -m src.estimate_iv
"""

import logging
import numpy as np
import pandas as pd
import pyfixest as pf

from src.config import DATA_PROCESSED

logger = logging.getLogger(__name__)


def load_panel(freq: str = "hourly") -> pd.DataFrame:
    """Load panel at specified frequency."""
    if freq == "hourly":
        path = DATA_PROCESSED / "panel.parquet"
    else:
        path = DATA_PROCESSED / f"panel_{freq}.parquet"

    df = pd.read_parquet(path)
    if "unit" not in df.columns:
        df["unit"] = df["region"] + "_" + df["instance_type"]
    if "year_month" not in df.columns:
        df["year_month"] = df["year"] * 100 + df["month"]
    if "ln_spot" not in df.columns:
        df["ln_spot"] = np.log(df["spot_price_usd"].clip(lower=0.001))
    if "ln_elec" not in df.columns:
        df["ln_elec"] = np.log(df["elec_price_local"].clip(lower=0.001))
    if "ln_gas" not in df.columns:
        df["ln_gas"] = np.log(df["henry_hub_usd_mmbtu"].clip(lower=0.001))
    return df


def run_iv():
    print("=" * 80)
    print("IV/2SLS ESTIMATION: Gas Price as Instrument for Electricity Price")
    print("=" * 80)

    # ── CAISO hourly (clean test) ──
    print("\n" + "─" * 80)
    print("A. CAISO HOURLY (the clean test)")
    print("─" * 80)

    panel = load_panel("hourly")
    caiso = panel[(~panel["stale"]) & (panel["market"] == "CAISO")].copy()
    caiso = caiso.dropna(subset=["spot_price_usd", "elec_price_local", "henry_hub_usd_mmbtu"])
    print(f"\nSample: {len(caiso):,} obs, {caiso.unit.nunique()} units")

    if len(caiso) > 100:
        # First stage: gas → electricity
        print("\n─── First stage: elec_price ~ gas_price | unit + year_month ───")
        fs = pf.feols(
            "elec_price_local ~ henry_hub_usd_mmbtu | unit + year_month",
            data=caiso, vcov={"CRV1": "unit"},
        )
        print(fs.summary())
        fs_f = fs.coef().iloc[0] / fs.se().iloc[0]
        print(f"  First-stage t-stat: {fs_f:.2f}")
        print(f"  First-stage F-stat: {fs_f**2:.2f}")
        if fs_f**2 < 10:
            print("  ⚠ WEAK INSTRUMENT (F < 10)")
        else:
            print("  ✓ Strong instrument (F ≥ 10)")

        # 2SLS: spot ~ elec (instrumented by gas) | unit + year_month
        print("\n─── 2SLS: spot_price ~ elec_price (IV: gas_price) | unit + year_month ───")
        try:
            iv = pf.feols(
                "spot_price_usd ~ 1 | unit + year_month | elec_price_local ~ henry_hub_usd_mmbtu",
                data=caiso, vcov={"CRV1": "unit"},
            )
            print(iv.summary())
        except Exception as e:
            print(f"  2SLS failed: {e}")
            print("  Trying manual 2SLS...")
            _manual_2sls(caiso, "spot_price_usd", "elec_price_local",
                         "henry_hub_usd_mmbtu", "unit", "year_month")

        # Log-log IV
        print("\n─── 2SLS log-log: ln(spot) ~ ln(elec) (IV: ln(gas)) ───")
        caiso_log = caiso.dropna(subset=["ln_spot", "ln_elec", "ln_gas"])
        if len(caiso_log) > 100:
            try:
                iv_log = pf.feols(
                    "ln_spot ~ 1 | unit + year_month | ln_elec ~ ln_gas",
                    data=caiso_log, vcov={"CRV1": "unit"},
                )
                print(iv_log.summary())
            except Exception as e:
                print(f"  Log-log 2SLS failed: {e}")
                _manual_2sls(caiso_log, "ln_spot", "ln_elec",
                             "ln_gas", "unit", "year_month")

    # ── Full panel (all markets with electricity + gas data) ──
    print("\n" + "─" * 80)
    print("B. FULL PANEL (all markets with electricity + gas)")
    print("─" * 80)

    full = panel[~panel["stale"]].dropna(
        subset=["spot_price_usd", "elec_price_local", "henry_hub_usd_mmbtu"]
    )
    print(f"\nSample: {len(full):,} obs, {full.unit.nunique()} units")
    print(f"Markets: {sorted(full.market.unique())}")

    if len(full) > 100:
        print("\n─── First stage ───")
        fs = pf.feols(
            "elec_price_local ~ henry_hub_usd_mmbtu | unit + year_month",
            data=full, vcov={"CRV1": "unit"},
        )
        print(fs.summary())
        fs_f = fs.coef().iloc[0] / fs.se().iloc[0]
        print(f"  First-stage F-stat: {fs_f**2:.2f}")

        print("\n─── 2SLS ───")
        try:
            iv = pf.feols(
                "spot_price_usd ~ 1 | unit + year_month | elec_price_local ~ henry_hub_usd_mmbtu",
                data=full, vcov={"CRV1": "unit"},
            )
            print(iv.summary())
        except Exception as e:
            print(f"  2SLS failed: {e}")
            _manual_2sls(full, "spot_price_usd", "elec_price_local",
                         "henry_hub_usd_mmbtu", "unit", "year_month")

    # ── Aggregated panels ──
    for freq in ["daily", "weekly", "monthly"]:
        print(f"\n" + "─" * 80)
        print(f"C. {freq.upper()} PANEL")
        print("─" * 80)

        agg = load_panel(freq)
        if agg.empty:
            print("  No data")
            continue

        est = agg.dropna(subset=["spot_price_usd", "elec_price_local", "henry_hub_usd_mmbtu"])
        if len(est) < 30:
            print(f"  Only {len(est)} obs, skipping")
            continue

        print(f"\nSample: {len(est)} obs, {est.unit.nunique()} units")

        # First stage
        fs = pf.feols(
            "elec_price_local ~ henry_hub_usd_mmbtu | unit",
            data=est, vcov={"CRV1": "unit"},
        )
        fs_f = (fs.coef().iloc[0] / fs.se().iloc[0]) ** 2
        print(f"  First-stage F-stat: {fs_f:.2f} {'✓' if fs_f >= 10 else '⚠ WEAK'}")

        # 2SLS
        try:
            iv = pf.feols(
                "spot_price_usd ~ 1 | unit | elec_price_local ~ henry_hub_usd_mmbtu",
                data=est, vcov={"CRV1": "unit"},
            )
            coef = iv.coef().iloc[0]
            se = iv.se().iloc[0]
            pval = iv.pvalue().iloc[0]
            print(f"  2SLS coef: {coef:.6f}  se={se:.6f}  p={pval:.4f}")
        except Exception as e:
            print(f"  2SLS failed: {e}")

        # CAISO only
        caiso_agg = est[est["market"] == "CAISO"]
        if len(caiso_agg) > 20:
            fs = pf.feols(
                "elec_price_local ~ henry_hub_usd_mmbtu | unit",
                data=caiso_agg, vcov={"CRV1": "unit"},
            )
            fs_f = (fs.coef().iloc[0] / fs.se().iloc[0]) ** 2
            try:
                iv = pf.feols(
                    "spot_price_usd ~ 1 | unit | elec_price_local ~ henry_hub_usd_mmbtu",
                    data=caiso_agg, vcov={"CRV1": "unit"},
                )
                coef = iv.coef().iloc[0]
                se = iv.se().iloc[0]
                pval = iv.pvalue().iloc[0]
                print(f"  CAISO 2SLS: coef={coef:.6f}  se={se:.6f}  p={pval:.4f}  F1={fs_f:.2f}")
            except Exception as e:
                print(f"  CAISO 2SLS failed: {e}")


def _manual_2sls(data, y_var, endog_var, instrument, unit_fe, time_fe):
    """Manual 2SLS when pyfixest syntax fails."""
    # First stage: regress endogenous on instrument with FE
    fs = pf.feols(
        f"{endog_var} ~ {instrument} | {unit_fe} + {time_fe}",
        data=data, vcov={"CRV1": unit_fe},
    )
    data = data.copy()
    data[f"{endog_var}_hat"] = fs.predict()

    # Second stage
    ss = pf.feols(
        f"{y_var} ~ {endog_var}_hat | {unit_fe} + {time_fe}",
        data=data, vcov={"CRV1": unit_fe},
    )
    print("  Manual 2SLS (note: SEs are not corrected for generated regressor):")
    print(ss.summary())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_iv()
