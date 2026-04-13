# Does energy actually shape AI? I checked the data.

There's a growing consensus among AI practitioners that energy — not chips, not data, not talent — is becoming the binding constraint on AI development.

The IEA's 2025 special report on *Energy and AI* put the numbers in stark relief: data centre electricity consumption reached roughly 415 TWh in 2024 and is projected to more than double to 945 TWh by 2030. The Uptime Institute's 2025 global survey found that power availability has overtaken all other operational constraints — grid capacity shortfalls are now actively blocking new data centre builds across regions. And then the Hormuz crisis of February 2026 stress-tested the whole system: crude flows through the Strait dropped to near zero, the IEA authorised its largest-ever release of emergency oil reserves (400 million barrels), and European gas prices surged roughly 70% in a matter of weeks.

The energy-AI narrative has real policy consequences. The European Union, already shaken by the 2022 gas crisis, has increasingly framed compute infrastructure as a sovereignty concern. Scholars have documented this shift — Blancato (2024) traces how the EU seeks to reverse strategic dependencies in its digital ecosystem, while Bendiek et al. (2024) map the contested politics of "sovereign cloud" across European member states. The underlying logic: if AI depends on energy, and energy is geopolitically vulnerable, then depending on foreign cloud providers for AI compute creates a compounding dependency.

But there's an assumption embedded in this logic that I haven't seen tested: **do energy costs actually reach AI users?**

## The theoretical question: pass-through

Whether input cost shocks reach end users is a classic question in industrial organisation economics. The answer depends on market structure. Weyl and Fabinger (2013), in the most general treatment, show that cost pass-through under imperfect competition depends on the curvature of demand and the conduct of firms — not just on whether a firm has market power. Bulow and Pfleiderer (1983) established early on that even the direction of the relationship is sensitive to functional form. The point is: you can't assume pass-through. You have to measure it.

Cloud computing is a highly concentrated market. According to Synergy Research (Q3 2025), the three largest providers — AWS, Microsoft Azure, and Google Cloud — together hold 63% of global cloud infrastructure revenue. In Europe, domestic providers hold just 15% of the local market. This is an oligopoly, and the IO literature gives us no strong prior on whether oligopolists absorb or pass through input cost shocks. It depends on the specifics.

So the empirical question is: when regional electricity prices spike — because of a gas crisis, a heatwave, or a geopolitical shock — do cloud GPU prices respond?

## The channels

Before looking at the data, it's worth mapping out the channels through which energy could shape AI development. I see at least five:

1. **The price channel**: Energy costs flow through to compute prices, making AI more expensive in energy-insecure regions. *This is the channel I can test.*

2. **The capacity channel**: Energy availability determines where data centres get built and how fast, shaping the geography of AI infrastructure. Lead times for combined-cycle gas power plants have jumped from 3.5 years in 2023 to 5 years in 2025, with costs up nearly 50%.

3. **The grid constraint channel**: Even where energy is affordable, interconnection queues and generation limits cap how much compute can be deployed. This is arguably the binding constraint practitioners keep flagging.

4. **The political channel**: Energy costs and security concerns drive policy responses — sovereignty pushes, data localisation, public compute investment.

5. **The environmental channel**: AI energy consumption creates political pressure around climate commitments, feeding back into governance frameworks.

These channels can operate independently. The price channel could be completely blocked while the political channel is highly active — which is, in fact, what the data suggest.

## The data (imperfect, but real)

I pulled AWS GPU spot prices — the prices you'd actually pay to rent GPUs by the hour — across six global regions: Virginia, Oregon, Ireland, Frankfurt, Tokyo, and Singapore. AWS spot prices fluctuate based on supply and demand, making them the closest thing we have to a market price for AI compute.

Then I matched these against regional electricity market prices: CAISO (California), and monthly wholesale prices for Germany and Ireland. I also pulled Henry Hub natural gas prices as a proxy for energy costs feeding into electricity generation.

The data isn't perfect. The spot price history from AWS only goes back about 90 days via their API, so I supplemented it with archived data from Zenodo, giving me coverage from mid-2022 to early 2026. The European electricity data is monthly rather than hourly. And 2025 has a gap where the archival data stops and the API data starts. But for the US West region (CAISO), I have proper hourly electricity prices matched against hourly GPU spot prices — roughly 50,000 clean observations.

[FIGURE 1: AWS GPU spot prices over time]

## The modelling challenge

The obvious approach — just correlate electricity prices with GPU prices — doesn't work. Both series are driven by other things (time trends, demand cycles, seasonal patterns) that would create spurious relationships. A naive correlation could show a link that's really just "both went up in 2024."

So I used a panel regression approach: tracking the same GPU type in the same region over time, with fixed effects that absorb permanent differences between regions and common trends across months. This isolates the question: within a given region and month, when electricity prices are unusually high, do GPU spot prices move?

For the US West region where I have hourly electricity data, this is a clean test. For Europe, the monthly electricity data means the identification is weaker — but I ran it with various specifications to be sure.

[FIGURE 2: Scatter — GPU spot price vs electricity price]

Look at that scatter plot. If energy costs passed through to GPU prices, you'd expect an upward slope — expensive electricity, expensive compute. Instead, the dots are flat. The GPU price for a given instance type is essentially random with respect to the electricity price at the time.

## Preliminary results

I want to emphasise that these are preliminary findings from a single cloud provider. I'm sharing them because the pattern is so consistent across specifications that I think it's worth discussing — but the full study, covering multiple providers and a longer time period, is ongoing.

I ran the estimation every way I could think of: levels and logs, contemporaneous and lagged electricity prices, hourly and daily and weekly and monthly aggregation, with and without gas prices as a control, with gas prices as an instrumental variable for electricity prices, first-differenced to account for non-stationarity. The coefficient on electricity prices is indistinguishable from zero in every specification.

[FIGURE 3: Coefficient plot]

Every dot is a different way of estimating the same basic question. The blue dots cluster around zero. The red shaded area shows where the coefficient would need to be if AWS were passing through energy costs — based on the actual power draw of these GPUs (300W to 3.2kW depending on the model). The estimated coefficients are nowhere near that range.

[FIGURE 4: Calibration]

I can statistically rule out full pass-through for every GPU type. The 95% confidence interval for the pass-through coefficient tops out at $0.000247 per GPU-hour per dollar of electricity — well below even the smallest GPU's expected energy cost of $0.000360.

## What does this suggest?

Let me be clear about what I can and can't claim. I have data from one provider, which means I've tested the price channel for AWS specifically. I can't generalise to other hyperscalers, let alone to smaller cloud providers. The European electricity data is too coarse for strong conclusions about EU-specific dynamics. And I'm looking at spot prices — one (admittedly important) slice of the compute market.

With those caveats, the preliminary finding is striking:

**The price channel appears to be blocked — at least at AWS.** When California electricity prices spike or European gas prices surge, your GPU rental price doesn't move. Not a little. Not with a lag. Not at all.

This is consistent with what the IO literature would predict for a firm with significant market power and the ability to smooth costs across a global infrastructure. AWS operates data centres in dozens of regions, negotiates long-term power purchase agreements, and faces demand that is relatively price-inelastic in the short run. It would be more surprising if they *did* pass through hourly electricity fluctuations.

But the finding has implications that go beyond market microstructure:

**For the sovereignty debate:** If hyperscalers insulate users from energy price shocks, then the energy-AI link that motivates the European sovereign compute push doesn't operate through the channel policymakers seem to assume. A domestic cloud provider running on the European grid would *not* have AWS's scale to absorb a 70% gas price spike. The sovereignty-through-self-sufficiency logic may backfire on exactly the dimension it's trying to protect — exposing European AI developers to energy volatility rather than shielding them from it.

**For the broader energy-AI narrative:** Energy may well be shaping AI development — but through the capacity and political channels, not through prices. The practitioners who say "energy is the constraint" are probably right about infrastructure buildout timelines and grid capacity. They may be wrong about cost.

## What comes next

I'm currently collecting daily GPU pricing data from five providers — AWS, Microsoft Azure, Google Cloud, Vast.ai (a GPU marketplace), and RunPod — along with matched electricity prices, gas prices, and temperature data across ten data centre cities. The key test: do marketplace providers like Vast.ai, where individual hosts set prices and pay their own electricity bills, show the pass-through that hyperscalers absorb? If so, this becomes a story about market power and market structure — not about whether energy matters, but about *who bears the cost*.

I'll publish the full analysis as a working paper once the data matures. In the meantime, the code and data pipeline are on GitHub — if you want to replicate or extend this, get in touch.

---

### References

Bendiek, A. et al. (2024). "'The Sovereign Cloud' in Europe: Diverging Nation State Preferences and Disputed Institutional Competences." *Journal of European Public Policy*.

Blancato, F. (2024). "The Cloud Sovereignty Nexus: How the European Union Seeks to Reverse Strategic Dependencies in Its Digital Ecosystem." *Policy & Internet*.

Bulow, J. and P. Pfleiderer (1983). "A Note on the Effect of Cost Changes on Prices." *Journal of Political Economy*, 91(1), 182–185.

IEA (2025). *Energy and AI*. Special Report. International Energy Agency, Paris.

IEA (2026). *Oil Market Report*, March 2026. International Energy Agency, Paris.

Synergy Research Group (2025). "Cloud Market Share Trends — Big Three Together Hold 63%." Q3 2025.

Uptime Institute (2025). *Global Data Center Survey Results 2025*.

Weyl, E.G. and M. Fabinger (2013). "Pass-Through as an Economic Tool: Principles of Incidence under Imperfect Competition." *Journal of Political Economy*, 121(3), 528–583.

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

Unit of observation: region × instance_type × hour. Six AWS regions, five GPU instance types (p3.2xlarge, p3.8xlarge, p4d.24xlarge, g5.xlarge, g5.2xlarge). After dropping stale forward-filled observations (periods without actual price changes), the estimation sample contains 275,976 fresh hourly observations, of which 152,337 have matched electricity prices.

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
- IV/2SLS using Henry Hub gas price as instrument (first-stage F > 10)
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
