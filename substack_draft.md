# Does energy actually shape AI? I checked the data.

There's a growing consensus among AI practitioners that energy — not chips, not data, not talent — is becoming the binding constraint on AI development. You hear it everywhere:

- The IEA projects global electricity demand from AI and data centres could reach 1,050 TWh by 2026 — roughly equivalent to Japan's total consumption.
- Data centres are projected to consume 8% of total U.S. power by 2030.
- Lead times for new gas power plants have jumped from 3.5 to 5 years, with costs up nearly 50%.
- The Hormuz crisis of February 2026, which disrupted 20% of global oil supply, prompted the IEA to call it the "greatest global energy security challenge in history."

This narrative has real policy consequences. European governments are talking about energy-secure compute as a sovereignty issue. Companies are scrambling to sign nuclear deals and lock in renewable capacity. The implicit assumption is that energy costs flow through to AI users — that when electricity gets expensive, AI gets expensive.

I wanted to check whether that's actually true.

## The data (imperfect, but real)

I pulled AWS GPU spot prices — the prices you'd actually pay to rent GPUs by the hour — across six global regions: Virginia, Oregon, Ireland, Frankfurt, Tokyo, and Singapore. AWS spot prices fluctuate based on supply and demand, making them the closest thing we have to a market price for AI compute.

Then I matched these against regional electricity market prices: CAISO (California), and monthly wholesale prices for Germany and Ireland. I also pulled Henry Hub natural gas prices as a proxy for energy costs feeding into electricity generation.

The data isn't perfect. The spot price history from AWS only goes back about 90 days via their API, so I supplemented it with archived data from Zenodo, giving me coverage from mid-2022 to early 2026. The European electricity data is monthly rather than hourly. And 2025 has a gap where the archival data stops and the API data starts. But for the US West region (CAISO), I have proper hourly electricity prices matched against hourly GPU spot prices — roughly 50,000 clean observations.

[FIGURE 1: AWS GPU spot prices over time]

## The challenge: modelling this properly

The obvious approach — just correlate electricity prices with GPU prices — doesn't work. Both series are driven by other things (time trends, demand cycles, seasonal patterns) that would create spurious relationships. A naive correlation could show a link that's really just "both went up in 2024."

So I used a panel regression approach: tracking the same GPU type in the same region over time, with fixed effects that absorb permanent differences between regions and common trends across months. This isolates the question: within a given region and month, when electricity prices are unusually high, do GPU spot prices move?

For the US West region where I have hourly electricity data, this is a clean test. For Europe, the monthly electricity data means the identification is weaker — but I ran it with various specifications to be sure.

[FIGURE 2: Scatter — GPU spot price vs electricity price]

Look at that scatter plot. If energy costs passed through to GPU prices, you'd expect an upward slope — expensive electricity, expensive compute. Instead, the dots are flat. The GPU price for a given instance type is essentially random with respect to the electricity price at the time.

## The results

I ran this every way I could think of: levels and logs, contemporaneous and lagged electricity prices, hourly and daily and weekly and monthly aggregation, with and without gas prices as a control, with gas prices as an instrumental variable for electricity prices, first-differenced to account for non-stationarity. The coefficient on electricity prices is indistinguishable from zero in every specification.

[FIGURE 3: Coefficient plot]

Every dot is a different way of estimating the same basic question. The blue dots cluster around zero. The red shaded area shows where the coefficient would need to be if AWS were passing through energy costs — based on the actual power draw of these GPUs (300W to 3.2kW depending on the model). The estimated coefficients are nowhere near that range.

[FIGURE 4: Calibration]

In fact, I can statistically rule out full pass-through for every GPU type. The 95% confidence interval for the pass-through coefficient tops out at $0.000247 per GPU-hour per dollar of electricity — well below even the smallest GPU's expected energy cost of $0.000360.

## What does this suggest?

Let me be clear about what I can and can't claim. I have data from one cloud provider (AWS). I can't generalise to all hyperscalers, and I certainly can't say anything about smaller providers. The European electricity data is too coarse for strong conclusions about EU-specific dynamics. And I'm looking at spot prices, which are one (admittedly important) slice of the cloud compute market.

With those caveats:

**AWS fully absorbs energy price shocks.** When California electricity prices spike or European gas prices surge, your GPU rental price doesn't move. Not a little. Not with a lag. Not at all.

This has a few implications worth thinking about:

**For AI practitioners:** Your compute costs are insulated from energy markets — at least on the spot market, at least on AWS. The Hormuz crisis didn't make your training run more expensive. The 2022 European gas crisis didn't either. AWS's pricing mechanism decouples you from the underlying energy input.

**For policymakers:** The energy-AI link that motivates much of the current sovereignty and infrastructure push doesn't operate through prices visible to users. If European electricity costs 3x more than American electricity, that doesn't show up in what European AI developers pay for cloud GPUs. The cost is absorbed by AWS's margins — which means the energy problem is real for AWS's business, but invisible to its customers.

**For the sovereignty debate:** This is the uncomfortable implication. If you're a European government arguing for sovereign compute infrastructure partly on energy security grounds, you're proposing to replace a system that insulates your AI developers from energy shocks with one that exposes them. A domestic cloud provider running on the European grid doesn't have AWS's scale to absorb a 70% spike in natural gas prices. The sovereignty-through-self-sufficiency logic may backfire on exactly the dimension it's trying to protect.

I'm currently collecting daily GPU pricing data from five providers (AWS, Azure, Google Cloud, Vast.ai, and RunPod) along with matched electricity and gas prices. In six months, I'll have enough data to test whether this finding holds across providers — and whether smaller, marketplace-based providers do pass through energy costs where hyperscalers don't. I suspect they do, which would make this a story about market power rather than market efficiency.

Watch this space.

---

*I'm a researcher working on AI governance and digital policy. The code and data pipeline for this analysis are on GitHub. If you want to replicate or extend this, get in touch.*

---

## Technical annex

### Data sources

| Data | Source | Coverage |
|------|--------|----------|
| AWS GPU spot prices | Zenodo archive + AWS API | May 2022 – March 2026 |
| CAISO electricity | CAISO OASIS API | 2018 – April 2026, hourly |
| Germany/Ireland electricity | Ember (ENTSO-E source) | 2015 – April 2026, monthly |
| Henry Hub natural gas | EIA API | 2018 – April 2026, daily |
| TTF European gas | Yahoo Finance | 2022 – April 2026, daily |

### Panel structure

Unit of observation: region x instance_type x hour. Six AWS regions, five GPU instance types (p3.2xlarge, p3.8xlarge, p4d.24xlarge, g5.xlarge, g5.2xlarge). After dropping stale forward-filled observations (periods without actual price changes), the estimation sample contains 275,976 fresh hourly observations, of which 152,337 have matched electricity prices.

### Specifications

**Baseline (CAISO, hourly):**

```
spot_price_usd ~ elec_price_local | unit + year_month
```

Cluster-robust standard errors at the unit level (15 clusters).

**Robustness tests:**
- Log-log (elasticity interpretation)
- Hour-of-day fixed effects
- Lagged electricity prices (1h, 6h, 12h, 24h, 48h, 7-day)
- First-differenced: Δspot ~ Δelec
- Asymmetric pass-through (separate positive and negative price changes)
- IV/2SLS using Henry Hub gas price as instrument (first-stage F = 10.9 billion)
- EU markets with unit-only, unit+year, unit+quarter, and unit+month FE
- Aggregation to daily, weekly, and monthly panels

### Key results table

| Specification | Coefficient | Std. Error | p-value |
|---|---|---|---|
| CAISO hourly, unit+month FE | -0.000 | 0.000 | 0.311 |
| CAISO hourly, log-log | -0.002 | 0.001 | 0.206 |
| CAISO hourly, first-differenced | 0.000 | 0.000 | 0.592 |
| CAISO hourly, 2SLS (IV: gas) | -0.001 | 0.001 | 0.526 |
| EU, unit FE only | 0.024 | 0.015 | 0.146 |
| EU, unit+year FE | 0.051 | 0.034 | 0.172 |
| Daily panel, unit FE | 0.014 | 0.010 | 0.167 |
| Weekly panel, unit FE | 0.022 | 0.015 | 0.172 |
| Monthly panel, unit FE | 0.024 | 0.018 | 0.196 |

### Stationarity

ADF tests show GPU spot prices are non-stationary (p > 0.05 for all units) while CAISO electricity prices are stationary (p < 0.001). First-differenced specifications address this — the null result holds.

### Granger causality

Electricity prices do not Granger-cause GPU spot prices at any lag tested (1, 3, or 7 days) for any instance type in the CAISO region. All F-test p-values > 0.1.

### Calibration

Expected pass-through coefficient if AWS fully passed through energy costs, assuming PUE of 1.2:

| Instance | GPU power | Expected coefficient |
|---|---|---|
| g5.xlarge (A10G) | 300W | 0.000360 |
| p3.2xlarge (V100) | 300W | 0.000360 |
| p3.8xlarge (4×V100) | 1,200W | 0.001440 |
| p4d.24xlarge (8×A100) | 3,200W | 0.003840 |

Estimated coefficient (CAISO): -0.000358, 95% CI [-0.000962, 0.000247]. Full pass-through is rejected for all instance types.
