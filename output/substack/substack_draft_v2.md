# How will energy markets shape AI development?

In February 2026, the Strait of Hormuz closed. Crude flows through the Strait dropped to near zero, and [European gas prices surged roughly 70% in a matter of weeks](https://www.investing.com/commodities/dutch-ttf-gas-c1-futures-historical-data). The [IEA called it the greatest global energy security challenge in its history, and authorised its largest-ever coordinated oil release](https://www.iea.org/news/iea-member-countries-to-carry-out-largest-ever-oil-stock-release-amid-market-disruptions-from-middle-east-conflict).

It was also a kind of natural experiment. For a couple of years, the people building AI systems have been saying that energy is becoming the binding constraint on AI development. [Sam Altman, at Davos in January 2024, said bluntly that "there's no way to get there without an energy breakthrough"](https://www.datacenterdynamics.com/en/news/ai-needs-energy-breakthroughs-including-fusion-says-openais-sam-altman/), warning that AI will need fusion or radically cheaper solar at massive scale. A couple of months later at Bosch Connected World, [Elon Musk predicted that "next year, you'll see they just can't find enough electricity to run all the chips."](https://newatlas.com/technology/elon-musk-ai/) [The IEA's Electricity 2024 report projects global data centre electricity demand could more than double by 2026](https://www.iea.org/reports/electricity-2024/executive-summary), reaching over 1,000 TWh, roughly the total energy consumption of Japan.

If this is right, a shock like Hormuz should eventually show up in AI.

## This is a political economy question

The framing matters. "Energy constrains AI" is often presented as an engineering problem: build more power plants, upgrade the grid, move on. The more interesting questions — at least to me — are distributional. Who bears the cost when energy gets expensive? Who has the optionality to move workloads across regions? Whose AI ambitions get constrained, and whose don't? These are not questions about physics or engineering. They are questions about markets and power.

Consider Europe's push for sovereign compute. Competitiveness, data privacy, and US legal reach drive much of the argument, but energy security is increasingly part of it: if AI depends on electricity and Europe's supply is more geopolitically exposed than America's, then relying on US-based clouds creates a compounding vulnerability. Mario Draghi's 2024 competitiveness report makes this link explicit, noting that [European firms already pay electricity prices "2–3 times those in the US."](https://commission.europa.eu/document/download/97e481fd-2dc3-412d-be4c-f152a8232961_en) The [US Department of Energy has made the mirror-image argument, calling power for AI a national security concern](https://www.energy.gov/topics/artificial-intelligence). Whether either argument holds up depends on what the energy–AI link actually looks like in practice.

## Four channels

Energy can shape AI through at least four channels, each operating on different timescales:

*Power infrastructure.* AI runs on data centres, and data centres need power that has to be generated, transmitted, and connected. New gas power plants now take several years to build; interconnection queues at the major US grid operators stretch into the late 2020s. [The Uptime Institute's 2025 global survey found that power availability has become a critical constraint blocking new builds](https://uptimeinstitute.com/about-ui/press-releases/uptimes-15th-annual-global-data-center-survey-results-shows-both-commitment-and-hesitancy). This channel operates over years, not weeks.

*Compute prices.* This channel asks whether expensive electricity shows up in expensive compute. It operates day to day — the only one of the four that does — and is the one most directly visible to AI users.

*Climate exposure.* Even when energy is abundant and affordable, AI's energy intensity creates emissions exposure. [Microsoft](https://www.bloomberg.com/news/articles/2024-05-15/microsoft-s-emissions-jump-29-as-ai-boom-drives-investment-in-data-centers) and [Google have both publicly struggled to stay on track with their climate commitments because of AI-driven data centre growth](https://www.theguardian.com/technology/article/2024/jul/02/google-ai-emissions). This channel operates over years to decades, through regulation, corporate sustainability targets, and reputational risk.

*Policy response.* Even if none of the above transmit cleanly, the belief that energy shapes AI drives policy action: public investment in national clouds, nuclear procurement deals tied explicitly to AI compute ([Microsoft's Three Mile Island purchase](https://www.npr.org/2024/09/20/nx-s1-5120581/three-mile-island-nuclear-power-plant-microsoft-ai), [Amazon's SMR investments](https://www.aboutamazon.com/news/sustainability/amazon-nuclear-small-modular-reactor-net-carbon-zero)). This channel operates on the political cycle — months to years.

This mapping builds on a growing literature on compute governance and cloud sovereignty: notably Vili Lehdonvirta's work on [the geography of compute](https://arxiv.org/abs/2504.04175), and Anderljung and Heim's on [compute as a policy lever](https://arxiv.org/abs/2402.08797). That work is largely conceptual or descriptive: it argues that compute matters and maps where it sits. It stops short of testing, empirically, how energy shocks actually move through the system.

## What Hormuz can and can't test

A sudden shock like Hormuz doesn't test most of these channels. Infrastructure constraints won't shift because of a single crisis — the turbine backlogs and grid queues were there before February and will be there after. Climate commitments move on annual or multi-year cycles. Policy responses may accelerate, but the effects take time to materialise and are hard to attribute to one event.

What a sudden shock *can* test is the compute price channel. If energy prices flow through to AI compute prices, a 70% spike in European gas should show up — quickly and measurably — in what users pay for GPU time. That's a clean, testable prediction.

## A first test: the compute price channel at AWS

Comprehensive data on this question are not immediately available. Historical GPU pricing isn't something most providers publish, and building a multi-provider dataset requires daily collection over months. I've started that process — snapshotting prices from five providers alongside matched electricity and gas data — but it will take time to mature. In the meantime, AWS does expose spot price history through its API, and I was able to supplement it with archived data going back to mid-2022. So that's where this preliminary analysis focuses: one hyperscaler, tested against regional electricity prices.

The mechanism is relatively clean: data centres buy electricity to run GPUs, then sell that compute capacity to AI developers. If electricity prices rise, data centre costs rise, and — unless providers absorb the shock — those costs should eventually show up in what customers pay.

I pulled AWS GPU spot prices across six regions, matched them to regional electricity prices (hourly for California, monthly for Germany and Ireland), and ran the obvious test: when electricity prices move, do GPU spot prices respond? Figure 1 plots daily average GPU spot prices against the daily average wholesale electricity price in California, one dot per GPU instance type per day. If energy costs were flowing through to the price of compute, you'd expect to see the clouds tilt upwards: higher electricity prices on the right, higher GPU prices above. That isn't what the data show.

![Figure 1. Daily average GPU spot price vs CAISO electricity price, US West](../fig2_scatter.png)

The scatter is flat. To be sure I wasn't missing anything, I tested the relationship in every way I could think of: levels, logs, contemporaneous and lagged electricity prices, first differences, with gas prices as a control and as an instrument. The coefficient on electricity prices is indistinguishable from zero in every specification.

![Figure 2. Estimated pass-through coefficient across specifications. The blue dots are estimates from individual regressions; red shading shows the range expected under full pass-through.](../fig3_coefficients.png)

Figure 2 summarises all of those specifications on one chart. Each blue dot is the estimated effect of a $1/MWh increase in electricity prices on the GPU spot price, from one regression; the horizontal lines are confidence intervals. The red shaded band shows where those estimates would need to land if AWS were fully passing through energy costs — calculated directly from the power draw of each GPU (around 300W to 3.2kW, depending on the instance type). The dots sit well to the left of the red band, clustered around zero. For the US West region, where I have hourly electricity data, I can statistically rule out full pass-through.

This probably shouldn't surprise us. AWS operates across dozens of regions, negotiates long-term power contracts, and has the scale to smooth cost shocks. Short-term electricity spikes hit its margins, not its prices. The caveat is that this is one hyperscaler. Other providers might behave differently: smaller cloud providers without AWS's scale, or GPU marketplaces where individual hosts pay their own electricity bills, may well pass costs through.

Testing that is harder than it sounds. AWS only exposes the last 90 days of spot price history through its API; most other providers don't publish historical pricing at all. So I've set up a [small pipeline on GitHub](https://github.com/hlynge/energy-cloud) that snapshots GPU prices from five providers daily, alongside matched electricity and gas data, and stores the data as it accumulates. In a few months, there should be enough to say whether the compute price channel is generally blocked, or whether it operates differently at smaller providers and marketplaces.

## Where this leaves us

So far, for this one provider, the compute price channel looks blocked. AI practitioners using AWS appear to be insulated from exactly the kind of shock Hormuz delivered. That's a preliminary finding worth knowing, but it's narrow: one hyperscaler, one channel, one slice of the cloud market.

The bigger question — how energy markets shape AI development — runs through channels that Hormuz can't illuminate in real time. Whether infrastructure bottlenecks steer AI capacity toward energy-secure regions, whether climate commitments constrain the buildout, whether governments reshape the landscape through industrial policy — these questions operate on timescales of years, and answering them will require different data and different methods. But the compute price channel offered a clean test, and the answer, at least at AWS, is clear: the shock didn't arrive.

Energy will shape AI. The question is how, and for whom.
