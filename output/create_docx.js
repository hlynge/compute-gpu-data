const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun,
        AlignmentType, HeadingLevel, BorderStyle, WidthType, ShadingType,
        LevelFormat, PageBreak } = require("docx");

const fig1 = fs.readFileSync("/Users/lynge/Nextcloud/Research/projects/energy-cloud/output/fig1_spot_prices.png");
const fig2 = fs.readFileSync("/Users/lynge/Nextcloud/Research/projects/energy-cloud/output/fig2_scatter.png");
const fig3 = fs.readFileSync("/Users/lynge/Nextcloud/Research/projects/energy-cloud/output/fig3_coefficients.png");
const fig4 = fs.readFileSync("/Users/lynge/Nextcloud/Research/projects/energy-cloud/output/fig4_calibration.png");

const border = { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC" };
const borders = { top: border, bottom: border, left: border, right: border };
const cellMargins = { top: 60, bottom: 60, left: 100, right: 100 };

function hCell(text, w) {
  return new TableCell({ borders, width: { size: w, type: WidthType.DXA },
    shading: { fill: "E8EEF4", type: ShadingType.CLEAR }, margins: cellMargins,
    children: [new Paragraph({ children: [new TextRun({ text, bold: true, font: "Georgia", size: 20 })] })] });
}
function tCell(text, w) {
  return new TableCell({ borders, width: { size: w, type: WidthType.DXA }, margins: cellMargins,
    children: [new Paragraph({ children: [new TextRun({ text, font: "Georgia", size: 20 })] })] });
}

function p(text, opts = {}) {
  const runs = [];
  const parts = text.split(/(\*\*[^*]+\*\*)/);
  for (const part of parts) {
    if (part.startsWith("**") && part.endsWith("**")) {
      runs.push(new TextRun({ text: part.slice(2, -2), bold: true, font: "Georgia", size: 22, ...opts }));
    } else {
      runs.push(new TextRun({ text: part, font: "Georgia", size: 22, ...opts }));
    }
  }
  return new Paragraph({ spacing: { after: 200, line: 320 }, children: runs });
}

function h(text, level) {
  const sizes = { 1: 36, 2: 28, 3: 24 };
  return new Paragraph({ heading: level, spacing: { before: 360, after: 240 },
    children: [new TextRun({ text, font: "Georgia", size: sizes[level === HeadingLevel.HEADING_1 ? 1 : level === HeadingLevel.HEADING_2 ? 2 : 3], bold: true })] });
}

function img(data, w, ht, cap) {
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200, after: 100 },
      children: [new ImageRun({ type: "png", data, transformation: { width: w, height: ht },
        altText: { title: cap, description: cap, name: cap } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 300 },
      children: [new TextRun({ text: cap, italics: true, font: "Georgia", size: 18, color: "666666" })] }),
  ];
}

function bullet(text) {
  const runs = [];
  const parts = text.split(/(\*\*[^*]+\*\*)/);
  for (const part of parts) {
    if (part.startsWith("**") && part.endsWith("**"))
      runs.push(new TextRun({ text: part.slice(2, -2), bold: true, font: "Georgia", size: 22 }));
    else runs.push(new TextRun({ text: part, font: "Georgia", size: 22 }));
  }
  return new Paragraph({ numbering: { reference: "bullets", level: 0 }, spacing: { after: 120 }, children: runs });
}

function numbered(text, ref) {
  const runs = [];
  const parts = text.split(/(\*\*[^*]+\*\*)/);
  for (const part of parts) {
    if (part.startsWith("**") && part.endsWith("**"))
      runs.push(new TextRun({ text: part.slice(2, -2), bold: true, font: "Georgia", size: 22 }));
    else runs.push(new TextRun({ text: part, font: "Georgia", size: 22 }));
  }
  return new Paragraph({ numbering: { reference: ref, level: 0 }, spacing: { after: 120 }, children: runs });
}

function ref(text) {
  return new Paragraph({ spacing: { after: 80 }, indent: { left: 480, hanging: 480 },
    children: [new TextRun({ text, font: "Georgia", size: 20 })] });
}

const doc = new Document({
  styles: {
    default: { document: { run: { font: "Georgia", size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 36, bold: true, font: "Georgia" },
        paragraph: { spacing: { before: 360, after: 240 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 28, bold: true, font: "Georgia" },
        paragraph: { spacing: { before: 300, after: 200 }, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 24, bold: true, font: "Georgia" },
        paragraph: { spacing: { before: 240, after: 160 }, outlineLevel: 2 } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "\u2022",
        alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
      { reference: "channels", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.",
        alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
    ],
  },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    children: [
      h("Does energy actually shape AI? I checked the data.", HeadingLevel.HEADING_1),

      // ── INTRO ──
      p("There\u2019s a growing consensus among AI practitioners that energy \u2014 not chips, not data, not talent \u2014 is becoming the binding constraint on AI development."),
      p("The IEA\u2019s 2025 special report on Energy and AI put the numbers in stark relief: data centre electricity consumption reached roughly 415 TWh in 2024 and is projected to more than double to 945 TWh by 2030. The Uptime Institute\u2019s 2025 global survey found that power availability has overtaken all other operational constraints \u2014 grid capacity shortfalls are now actively blocking new data centre builds across regions. And then the Hormuz crisis of February 2026 stress-tested the whole system: crude flows through the Strait dropped to near zero, the IEA authorised its largest-ever release of emergency oil reserves (400 million barrels), and European gas prices surged roughly 70% in a matter of weeks."),
      p("The energy-AI narrative has real policy consequences. The European Union, already shaken by the 2022 gas crisis, has increasingly framed compute infrastructure as a sovereignty concern. Scholars have documented this shift \u2014 Blancato (2024) traces how the EU seeks to reverse strategic dependencies in its digital ecosystem, while Bendiek et al. (2024) map the contested politics of \u201Csovereign cloud\u201D across European member states. The underlying logic: if AI depends on energy, and energy is geopolitically vulnerable, then depending on foreign cloud providers for AI compute creates a compounding dependency."),
      p("But there\u2019s an assumption embedded in this logic that I haven\u2019t seen tested: **do energy costs actually reach AI users?**"),

      // ── THEORY ──
      h("The theoretical question: pass-through", HeadingLevel.HEADING_2),
      p("Whether input cost shocks reach end users is a classic question in industrial organisation economics. The answer depends on market structure. Weyl and Fabinger (2013), in the most general treatment, show that cost pass-through under imperfect competition depends on the curvature of demand and the conduct of firms \u2014 not just on whether a firm has market power. Bulow and Pfleiderer (1983) established early on that even the direction of the relationship is sensitive to functional form. The point is: you can\u2019t assume pass-through. You have to measure it."),
      p("Cloud computing is a highly concentrated market. According to Synergy Research (Q3 2025), the three largest providers \u2014 AWS, Microsoft Azure, and Google Cloud \u2014 together hold 63% of global cloud infrastructure revenue. In Europe, domestic providers hold just 15% of the local market. This is an oligopoly, and the IO literature gives us no strong prior on whether oligopolists absorb or pass through input cost shocks. It depends on the specifics."),
      p("So the empirical question is: when regional electricity prices spike \u2014 because of a gas crisis, a heatwave, or a geopolitical shock \u2014 do cloud GPU prices respond?"),

      // ── CHANNELS ──
      h("The channels", HeadingLevel.HEADING_2),
      p("Before looking at the data, it\u2019s worth mapping out the channels through which energy could shape AI development. I see at least five:"),
      numbered("**The price channel**: Energy costs flow through to compute prices, making AI more expensive in energy-insecure regions. This is the channel I can test.", "channels"),
      numbered("**The capacity channel**: Energy availability determines where data centres get built and how fast, shaping the geography of AI infrastructure. Lead times for combined-cycle gas power plants have jumped from 3.5 years in 2023 to 5 years in 2025, with costs up nearly 50%.", "channels"),
      numbered("**The grid constraint channel**: Even where energy is affordable, interconnection queues and generation limits cap how much compute can be deployed. This is arguably the binding constraint practitioners keep flagging.", "channels"),
      numbered("**The political channel**: Energy costs and security concerns drive policy responses \u2014 sovereignty pushes, data localisation, public compute investment.", "channels"),
      numbered("**The environmental channel**: AI energy consumption creates political pressure around climate commitments, feeding back into governance frameworks.", "channels"),
      p("These channels can operate independently. The price channel could be completely blocked while the political channel is highly active \u2014 which is, in fact, what the data suggest."),

      // ── DATA ──
      h("The data (imperfect, but real)", HeadingLevel.HEADING_2),
      p("I pulled AWS GPU spot prices \u2014 the prices you\u2019d actually pay to rent GPUs by the hour \u2014 across six global regions: Virginia, Oregon, Ireland, Frankfurt, Tokyo, and Singapore. AWS spot prices fluctuate based on supply and demand, making them the closest thing we have to a market price for AI compute."),
      p("Then I matched these against regional electricity market prices: CAISO (California), and monthly wholesale prices for Germany and Ireland. I also pulled Henry Hub natural gas prices as a proxy for energy costs feeding into electricity generation."),
      p("The data isn\u2019t perfect. The spot price history from AWS only goes back about 90 days via their API, so I supplemented it with archived data from Zenodo, giving me coverage from mid-2022 to early 2026. The European electricity data is monthly rather than hourly. And 2025 has a gap where the archival data stops and the API data starts. But for the US West region (CAISO), I have proper hourly electricity prices matched against hourly GPU spot prices \u2014 roughly 50,000 clean observations."),
      ...img(fig1, 580, 240, "Figure 1: AWS GPU spot prices (V100) by region, weekly average"),

      // ── MODELLING ──
      h("The modelling challenge", HeadingLevel.HEADING_2),
      p("The obvious approach \u2014 just correlate electricity prices with GPU prices \u2014 doesn\u2019t work. Both series are driven by other things (time trends, demand cycles, seasonal patterns) that would create spurious relationships. A naive correlation could show a link that\u2019s really just \u201Cboth went up in 2024.\u201D"),
      p("So I used a panel regression approach: tracking the same GPU type in the same region over time, with fixed effects that absorb permanent differences between regions and common trends across months. This isolates the question: within a given region and month, when electricity prices are unusually high, do GPU spot prices move?"),
      p("For the US West region where I have hourly electricity data, this is a clean test. For Europe, the monthly electricity data means the identification is weaker \u2014 but I ran it with various specifications to be sure."),
      ...img(fig2, 480, 360, "Figure 2: Daily average GPU spot price vs. electricity price (US West)"),
      p("Look at that scatter plot. If energy costs passed through to GPU prices, you\u2019d expect an upward slope \u2014 expensive electricity, expensive compute. Instead, the dots are flat. The GPU price for a given instance type is essentially random with respect to the electricity price at the time."),

      // ── RESULTS ──
      h("Preliminary results", HeadingLevel.HEADING_2),
      p("I want to emphasise that these are preliminary findings from a single cloud provider. I\u2019m sharing them because the pattern is so consistent across specifications that I think it\u2019s worth discussing \u2014 but the full study, covering multiple providers and a longer time period, is ongoing."),
      p("I ran the estimation every way I could think of: levels and logs, contemporaneous and lagged electricity prices, hourly and daily and weekly and monthly aggregation, with and without gas prices as a control, with gas prices as an instrumental variable for electricity prices, first-differenced to account for non-stationarity. The coefficient on electricity prices is indistinguishable from zero in every specification."),
      ...img(fig3, 560, 280, "Figure 3: Energy cost pass-through coefficient across specifications"),
      p("Every dot is a different way of estimating the same basic question. The blue dots cluster around zero. The red shaded area shows where the coefficient would need to be if AWS were passing through energy costs \u2014 based on the actual power draw of these GPUs (300W to 3.2kW depending on the model). The estimated coefficients are nowhere near that range."),
      ...img(fig4, 500, 260, "Figure 4: Can we rule out full energy cost pass-through?"),
      p("I can statistically rule out full pass-through for every GPU type. The 95% confidence interval for the pass-through coefficient tops out at $0.000247 per GPU-hour per dollar of electricity \u2014 well below even the smallest GPU\u2019s expected energy cost of $0.000360."),

      // ── IMPLICATIONS ──
      h("What does this suggest?", HeadingLevel.HEADING_2),
      p("Let me be clear about what I can and can\u2019t claim. I have data from one provider, which means I\u2019ve tested the price channel for AWS specifically. I can\u2019t generalise to other hyperscalers, let alone to smaller cloud providers. The European electricity data is too coarse for strong conclusions about EU-specific dynamics. And I\u2019m looking at spot prices \u2014 one (admittedly important) slice of the compute market."),
      p("With those caveats, the preliminary finding is striking:"),
      p("**The price channel appears to be blocked \u2014 at least at AWS.** When California electricity prices spike or European gas prices surge, your GPU rental price doesn\u2019t move. Not a little. Not with a lag. Not at all."),
      p("This is consistent with what the IO literature would predict for a firm with significant market power and the ability to smooth costs across a global infrastructure. AWS operates data centres in dozens of regions, negotiates long-term power purchase agreements, and faces demand that is relatively price-inelastic in the short run. It would be more surprising if they did pass through hourly electricity fluctuations."),
      p("But the finding has implications that go beyond market microstructure:"),
      p("**For the sovereignty debate:** If hyperscalers insulate users from energy price shocks, then the energy-AI link that motivates the European sovereign compute push doesn\u2019t operate through the channel policymakers seem to assume. A domestic cloud provider running on the European grid would not have AWS\u2019s scale to absorb a 70% gas price spike. The sovereignty-through-self-sufficiency logic may backfire on exactly the dimension it\u2019s trying to protect \u2014 exposing European AI developers to energy volatility rather than shielding them from it."),
      p("**For the broader energy-AI narrative:** Energy may well be shaping AI development \u2014 but through the capacity and political channels, not through prices. The practitioners who say \u201Cenergy is the constraint\u201D are probably right about infrastructure buildout timelines and grid capacity. They may be wrong about cost."),

      // ── WHAT COMES NEXT ──
      h("What comes next", HeadingLevel.HEADING_2),
      p("I\u2019m currently collecting daily GPU pricing data from five providers \u2014 AWS, Microsoft Azure, Google Cloud, Vast.ai (a GPU marketplace), and RunPod \u2014 along with matched electricity prices, gas prices, and temperature data across ten data centre cities. The key test: do marketplace providers like Vast.ai, where individual hosts set prices and pay their own electricity bills, show the pass-through that hyperscalers absorb? If so, this becomes a story about market power and market structure \u2014 not about whether energy matters, but about who bears the cost."),
      p("I\u2019ll publish the full analysis as a working paper once the data matures. In the meantime, the code and data pipeline are on GitHub \u2014 if you want to replicate or extend this, get in touch."),

      // ── SEPARATOR ──
      new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "CCCCCC", space: 1 } }, spacing: { before: 400, after: 300 }, children: [] }),

      // ── REFERENCES ──
      h("References", HeadingLevel.HEADING_3),
      ref("Bendiek, A. et al. (2024). \u201C\u2018The Sovereign Cloud\u2019 in Europe: Diverging Nation State Preferences and Disputed Institutional Competences.\u201D Journal of European Public Policy."),
      ref("Blancato, F. (2024). \u201CThe Cloud Sovereignty Nexus: How the European Union Seeks to Reverse Strategic Dependencies in Its Digital Ecosystem.\u201D Policy & Internet."),
      ref("Bulow, J. and P. Pfleiderer (1983). \u201CA Note on the Effect of Cost Changes on Prices.\u201D Journal of Political Economy, 91(1), 182\u2013185."),
      ref("IEA (2025). Energy and AI. Special Report. International Energy Agency, Paris."),
      ref("IEA (2026). Oil Market Report, March 2026. International Energy Agency, Paris."),
      ref("Synergy Research Group (2025). \u201CCloud Market Share Trends \u2014 Big Three Together Hold 63%.\u201D Q3 2025."),
      ref("Uptime Institute (2025). Global Data Center Survey Results 2025."),
      ref("Weyl, E.G. and M. Fabinger (2013). \u201CPass-Through as an Economic Tool: Principles of Incidence under Imperfect Competition.\u201D Journal of Political Economy, 121(3), 528\u2013583."),

      // ── PAGE BREAK ──
      new Paragraph({ children: [new PageBreak()] }),

      // ── TECHNICAL ANNEX ──
      h("Technical annex", HeadingLevel.HEADING_2),

      h("Data sources", HeadingLevel.HEADING_3),
      new Table({ width: { size: 9026, type: WidthType.DXA }, columnWidths: [2500, 3200, 3326],
        rows: [
          new TableRow({ children: [hCell("Data", 2500), hCell("Source", 3200), hCell("Coverage", 3326)] }),
          new TableRow({ children: [tCell("AWS GPU spot prices", 2500), tCell("Zenodo archive + AWS API", 3200), tCell("May 2022 \u2013 March 2026", 3326)] }),
          new TableRow({ children: [tCell("CAISO electricity", 2500), tCell("CAISO OASIS API", 3200), tCell("2018 \u2013 April 2026, hourly", 3326)] }),
          new TableRow({ children: [tCell("Germany/Ireland electricity", 2500), tCell("Ember (ENTSO-E source)", 3200), tCell("2015 \u2013 April 2026, monthly", 3326)] }),
          new TableRow({ children: [tCell("Henry Hub natural gas", 2500), tCell("EIA API", 3200), tCell("2018 \u2013 April 2026, daily", 3326)] }),
          new TableRow({ children: [tCell("TTF European gas", 2500), tCell("Yahoo Finance", 3200), tCell("2022 \u2013 April 2026, daily", 3326)] }),
        ] }),

      h("Panel structure", HeadingLevel.HEADING_3),
      p("Unit of observation: region \u00D7 instance_type \u00D7 hour. Six AWS regions, five GPU instance types (p3.2xlarge, p3.8xlarge, p4d.24xlarge, g5.xlarge, g5.2xlarge). After dropping stale forward-filled observations (periods without actual price changes), the estimation sample contains 275,976 fresh hourly observations, of which 152,337 have matched electricity prices."),

      h("Specifications", HeadingLevel.HEADING_3),
      p("**Baseline (CAISO, hourly):**"),
      new Paragraph({ spacing: { after: 100 }, indent: { left: 360 },
        children: [new TextRun({ text: "spot_price_usd ~ elec_price_local | unit + year_month", font: "Courier New", size: 20 })] }),
      p("Cluster-robust standard errors at the unit level (15 clusters)."),
      p("**Robustness tests:**"),
      bullet("Log-log (elasticity interpretation)"),
      bullet("Hour-of-day fixed effects"),
      bullet("Lagged electricity prices (1h, 6h, 12h, 24h, 48h, 7-day)"),
      bullet("First-differenced: \u0394spot ~ \u0394elec"),
      bullet("Asymmetric pass-through (separate positive and negative price changes)"),
      bullet("IV/2SLS using Henry Hub gas price as instrument (first-stage F > 10)"),
      bullet("EU markets with unit-only, unit+year, unit+quarter, and unit+month FE"),
      bullet("Aggregation to daily, weekly, and monthly panels"),

      h("Key results", HeadingLevel.HEADING_3),
      new Table({ width: { size: 9026, type: WidthType.DXA }, columnWidths: [3800, 1742, 1742, 1742],
        rows: [
          new TableRow({ children: [hCell("Specification", 3800), hCell("Coefficient", 1742), hCell("Std. Error", 1742), hCell("p-value", 1742)] }),
          new TableRow({ children: [tCell("CAISO hourly, unit+month FE", 3800), tCell("-0.000", 1742), tCell("0.000", 1742), tCell("0.311", 1742)] }),
          new TableRow({ children: [tCell("CAISO hourly, log-log", 3800), tCell("-0.002", 1742), tCell("0.001", 1742), tCell("0.206", 1742)] }),
          new TableRow({ children: [tCell("CAISO hourly, first-differenced", 3800), tCell("0.000", 1742), tCell("0.000", 1742), tCell("0.592", 1742)] }),
          new TableRow({ children: [tCell("CAISO hourly, 2SLS (IV: gas)", 3800), tCell("-0.001", 1742), tCell("0.001", 1742), tCell("0.526", 1742)] }),
          new TableRow({ children: [tCell("EU, unit FE only", 3800), tCell("0.024", 1742), tCell("0.015", 1742), tCell("0.146", 1742)] }),
          new TableRow({ children: [tCell("EU, unit+year FE", 3800), tCell("0.051", 1742), tCell("0.034", 1742), tCell("0.172", 1742)] }),
          new TableRow({ children: [tCell("Daily panel, unit FE", 3800), tCell("0.014", 1742), tCell("0.010", 1742), tCell("0.167", 1742)] }),
          new TableRow({ children: [tCell("Weekly panel, unit FE", 3800), tCell("0.022", 1742), tCell("0.015", 1742), tCell("0.172", 1742)] }),
          new TableRow({ children: [tCell("Monthly panel, unit FE", 3800), tCell("0.024", 1742), tCell("0.018", 1742), tCell("0.196", 1742)] }),
        ] }),

      h("Stationarity", HeadingLevel.HEADING_3),
      p("ADF tests show GPU spot prices are non-stationary (p > 0.05 for all units) while CAISO electricity prices are stationary (p < 0.001). First-differenced specifications address this \u2014 the null result holds."),

      h("Granger causality", HeadingLevel.HEADING_3),
      p("Electricity prices do not Granger-cause GPU spot prices at any lag tested (1, 3, or 7 days) for any instance type in the CAISO region. All F-test p-values > 0.1."),

      h("Calibration", HeadingLevel.HEADING_3),
      p("Expected pass-through coefficient if AWS fully passed through energy costs, assuming PUE of 1.2:"),
      new Table({ width: { size: 9026, type: WidthType.DXA }, columnWidths: [3500, 2263, 3263],
        rows: [
          new TableRow({ children: [hCell("Instance", 3500), hCell("GPU power", 2263), hCell("Expected coefficient", 3263)] }),
          new TableRow({ children: [tCell("g5.xlarge (A10G)", 3500), tCell("300W", 2263), tCell("0.000360", 3263)] }),
          new TableRow({ children: [tCell("p3.2xlarge (V100)", 3500), tCell("300W", 2263), tCell("0.000360", 3263)] }),
          new TableRow({ children: [tCell("p3.8xlarge (4\u00D7V100)", 3500), tCell("1,200W", 2263), tCell("0.001440", 3263)] }),
          new TableRow({ children: [tCell("p4d.24xlarge (8\u00D7A100)", 3500), tCell("3,200W", 2263), tCell("0.003840", 3263)] }),
        ] }),
      new Paragraph({ spacing: { before: 200 }, children: [] }),
      p("Estimated coefficient (CAISO): -0.000358, 95% CI [-0.000962, 0.000247]. Full pass-through is rejected for all instance types."),
    ],
  }],
});

Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync("/Users/lynge/Nextcloud/Research/projects/energy-cloud/output/substack_draft.docx", buffer);
  console.log("DOCX created successfully");
});
