// Build reports/presentation.pptx from deck_data.json and the report figures.
// The design follows the deck submitted at the hackathon: navy and amber,
// Cambria headings, Calibri body. Every number comes from deck_data.json,
// which deck_data.py reads from pipeline_output/. Usually called by build.sh.
// usage: node build_deck.js <deck_data.json> <figures_dir> <out.pptx>
const path = require("path");
const pptxgen = require("pptxgenjs");
const [, , dataPath, figDir, outPath] = process.argv;
if (!dataPath || !figDir || !outPath) {
  console.error("usage: node build_deck.js <deck_data.json> <figures_dir> <out.pptx>");
  process.exit(2);
}
const D = require(path.resolve(dataPath));

const NAVY = "13233F", NAVY2 = "1C2E4A", AMBER = "C9821F", AMBER2 = "E8A33D", WHITE = "FFFFFF";
const CARD = "F4F6F9", LINE = "E2E6ED", TEXT = "3B4457", MUTED = "6B7488", SOFT = "8B93A6";
const GREEN = "2E7D4F", RED = "C1443A", PALE_RED = "FBEDEC", PALE_GREEN = "EAF4EE", ICE = "AEB8CC";
const HEAD = "Cambria", BODY = "Calibri";
const W = 13.333, X0 = 0.6, CW = W - 2 * X0;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "Sarina Mahmoudi, Mohammad Mahdi Taati, Zahra Rahmani";
pres.title = "Promotion Analysis and Optimization";
pres.subject = "Causal analysis of 30 retail promotion campaigns";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

const FOOT = "POL2 HACKATHON — PROMOTION ANALYSIS & OPTIMIZATION · REVISED";
function master(name, bg, footColor) {
  pres.defineSlideMaster({
    title: name,
    background: { color: bg },
    objects: [{ text: { text: FOOT, options: { x: X0, y: 7.05, w: 8, h: 0.3, fontFace: BODY, fontSize: 8, color: footColor, charSpacing: 1, margin: 0 } } }],
    slideNumber: { x: W - X0 - 0.6, y: 7.05, w: 0.6, h: 0.3, fontFace: BODY, fontSize: 8, color: footColor, align: "right" },
  });
}
master("LIGHT", WHITE, SOFT);
master("DARK", NAVY, "8A97B0");

const fmt = (x, d = 2) => (x < 0 ? "−" : "") + Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const ci = (lo, hi, d = 2) => `${fmt(lo, d)} to ${fmt(hi, d)}`;
const row = (c) => D.rows.find((r) => r.c === c);
const c19 = row(19);
const c4 = row(4);
const nTested = D.rows.length;

let section = null;
function slide(kind, sec) {
  if (sec !== section) { pres.addSection({ title: sec }); section = sec; }
  return pres.addSlide({ masterName: kind, sectionTitle: sec });
}
function header(s, kicker, title, dark = false) {
  s.addText(kicker.toUpperCase(), { x: X0, y: 0.4, w: CW, h: 0.3, fontFace: BODY, fontSize: 11, bold: true, color: AMBER, charSpacing: 2, margin: 0, isTextBox: true });
  s.addText(title, { x: X0, y: 0.72, w: CW, h: 0.7, fontFace: HEAD, fontSize: 28, bold: true, color: dark ? WHITE : NAVY, margin: 0, valign: "top", isTextBox: true });
}
function card(s, x, y, w, h, fill = CARD, line = LINE) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: line, width: 0.75 }, rectRadius: 0.08 });
}
function badge(s, x, y, label, fill = AMBER, d = 0.42) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill } });
  s.addText(label, { x, y, w: d, h: d, fontFace: BODY, fontSize: 12, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
}
function text(s, t, o) { s.addText(t, Object.assign({ fontFace: BODY, fontSize: 13, color: TEXT, margin: 0, valign: "top", isTextBox: true }, o)); }
function fig(s, name, x, y, w, h, alt) { s.addImage({ path: path.join(figDir, name), x, y, w, h, altText: alt }); }

// ---------------------------------------------------------------- 1. Title
{
  const s = slide("DARK", "Summary");
  s.addShape(pres.shapes.OVAL, { x: 9.2, y: 3.6, w: 5.2, h: 5.2, fill: { color: NAVY2 }, line: { color: NAVY2 } });
  text(s, "POL2 HACKATHON", { x: 0.9, y: 1.6, w: 6, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 3 });
  s.addText("Promotion Analysis\n& Optimization", { x: 0.9, y: 2.0, w: 8, h: 1.9, fontFace: HEAD, fontSize: 46, bold: true, color: WHITE, margin: 0, valign: "top", isTextBox: true });
  text(s, "Which campaigns actually made money, and what to test next", { x: 0.9, y: 4.1, w: 8, h: 0.4, fontSize: 16, italic: true, color: ICE });
  text(s, "Sarina Mahmoudi, Mohammad Mahdi Taati, Zahra Rahmani", { x: 0.9, y: 5.0, w: 8, h: 0.3, fontSize: 12, color: SOFT });
  text(s, "Revised after the hackathon: every number re-estimated with the corrected method", { x: 0.9, y: 5.35, w: 8, h: 0.3, fontSize: 12, color: SOFT });
  s.addNotes("Revised version of the deck we submitted. The method was corrected after the hackathon; the changes are listed in docs/CHANGES_SINCE_HACKATHON.md.");
}

// ---------------------------------------------------------------- 2. Executive summary
{
  const s = slide("DARK", "Summary");
  header(s, "00 · Executive summary", "The honest headline, stated up front", true);
  const stats = [
    ["30", "campaigns analyzed", "with one causal design for all", WHITE],
    [String(D.rows.length), "can be measured", `the other ${D.not_est.length} overlap with other campaigns`, AMBER2],
    [String(D.verdicts["Confirmed profit"] || 0), "confirmed profit", `campaign 19, on ${c19.n} households`, "7FC49B"],
    ["0", "losses beyond chance", `none of the ${nTested} is confirmed to lose money`, "E38B83"],
  ];
  const cw = (CW - 3 * 0.25) / 4;
  stats.forEach(([big, lab, sub, col], i) => {
    const x = X0 + i * (cw + 0.25);
    card(s, x, 1.65, cw, 1.75, NAVY2, "2A3D5C");
    s.addText(big, { x: x + 0.25, y: 1.8, w: cw - 0.5, h: 0.8, fontFace: HEAD, fontSize: 46, bold: true, color: col, margin: 0, isTextBox: true });
    text(s, lab.toUpperCase(), { x: x + 0.25, y: 2.62, w: cw - 0.5, h: 0.3, fontSize: 11, bold: true, color: WHITE, charSpacing: 1 });
    text(s, sub, { x: x + 0.25, y: 2.92, w: cw - 0.5, h: 0.4, fontSize: 11, color: ICE });
  });
  card(s, X0, 3.65, CW, 1.45, NAVY2, "2A3D5C");
  badge(s, X0 + 0.3, 3.95, "→");
  text(s, "RECOMMENDED NEXT STEP", { x: X0 + 0.95, y: 3.82, w: 10, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 2 });
  s.addText("Re-test campaign 19's mechanic with a randomized 20% holdout, and stop overlapping campaigns", { x: X0 + 0.95, y: 4.12, w: CW - 1.2, h: 0.4, fontFace: HEAD, fontSize: 17, bold: true, color: WHITE, margin: 0, isTextBox: true });
  text(s, `Expected profit for a campaign picked as best: ${fmt(D.profile.exp, 3)} $ per household-week (SE ${fmt(D.profile.exp_se, 3)}), measured on households that played no part in picking it.`, { x: X0 + 0.95, y: 4.58, w: CW - 1.2, h: 0.4, fontSize: 12, color: ICE });
  card(s, X0, 5.3, CW, 1.45, NAVY2, "2A3D5C");
  text(s, "METHOD, IN TWO SENTENCES", { x: X0 + 0.3, y: 5.45, w: 10, h: 0.3, fontSize: 11, bold: true, color: SOFT, charSpacing: 2 });
  text(s, "For each campaign we compare how targeted households' spend on the promoted products changed with how it changed for households the campaign did not target (difference-in-differences). Every estimate must pass a placebo test, a pre-trend test and a held-out check before it counts, and profit counts only the discounts the retailer pays itself.", { x: X0 + 0.3, y: 5.78, w: CW - 0.6, h: 0.85, fontSize: 12.5, color: WHITE });
  s.addNotes(`${nTested} of 30 campaigns can be measured. One shows a lift and a profit beyond chance, campaign 19, and both survive a correction for testing ${nTested} campaigns. But it rests on ${c19.n} households, of which ${D.c19.buyers} bought the products and ${c19.redeemed} redeemed a coupon, so it needs a randomized re-test. No campaign loses money beyond chance.`);
}

// ---------------------------------------------------------------- 3. Framing
{
  const s = slide("LIGHT", "Framing");
  header(s, "01 · Problem framing", "Six business questions, and how far we got");
  const qs = [
    ["Q1", "Did promotions genuinely increase sales?", `One campaign of ${nTested} shows a lift beyond chance`, GREEN],
    ["Q2", "How much would have happened anyway?", "Estimated from households not targeted, per campaign", GREEN],
    ["Q3", "Did it take sales from other products?", "Measured, but not separable from drift: reported, not counted", AMBER],
    ["Q4", "Did profit cover the cost of the discount?", "Answered per campaign, with intervals and totals", GREEN],
    ["Q5", "Which kind of campaign or customer did better?", "None: no segment or buyer group differs", GREEN],
    ["Q6", "What's next, and how should budget be allocated?", "A randomized test; no budget split to make yet", AMBER],
  ];
  const cw = (CW - 0.3) / 2;
  qs.forEach(([q, t, a, col], i) => {
    const x = X0 + (i % 2) * (cw + 0.3), y = 1.6 + Math.floor(i / 2) * 1.2;
    card(s, x, y, cw, 1.0);
    badge(s, x + 0.25, y + 0.28, q, NAVY, 0.46);
    text(s, t, { x: x + 0.9, y: y + 0.17, w: cw - 1.1, h: 0.35, fontSize: 14, bold: true, color: NAVY });
    text(s, a, { x: x + 0.9, y: y + 0.55, w: cw - 1.1, h: 0.3, fontSize: 12, color: col, bold: true });
  });
  card(s, X0, 5.35, CW, 1.05, "EEF1F6");
  text(s, [
    { text: "What we did not attempt: ", options: { bold: true, color: NAVY } },
    { text: "calendar timing (the data numbers days but gives no dates), and households by demographics (only about half of the targeted ones have them; we compare lighter and heavier buyers instead). With one campaign showing a lift, there is nothing yet to split a budget over." },
  ], { x: X0 + 0.3, y: 5.52, w: CW - 0.6, h: 0.75, fontSize: 13 });
}

// ---------------------------------------------------------------- 4. Method
{
  const s = slide("LIGHT", "Method");
  header(s, "02 · Method & baseline", "How we know what sales would have been anyway");
  text(s, "A campaign's sales number means nothing alone: season, trend and price move it too. We need a credible stand-in for what each targeted household would have spent without the campaign.", { x: X0, y: 1.45, w: CW, h: 0.6, fontSize: 13, italic: true, color: MUTED });
  const steps = [
    ["1", "Compare", "Targeted households against all households the campaign did not target: the change in spend on the promoted products from a baseline (their usual repurchase gap, 4 to 12 weeks) to the campaign weeks. Overlapping households are left out."],
    ["2", "Pool", "Each estimate is pulled toward the mean of its campaign type (empirical Bayes), so a small, noisy campaign cannot rank high by chance. Campaigns with fewer than 10 clean households get no estimate."],
    ["3", "Stress-test", `Placebo test on 2,000 fake treated groups; a pre-trend test on the windows before the baseline; the best campaigns re-estimated on a held-out half of the households; a correction for testing ${nTested} campaigns at once.`],
  ];
  const cw = (CW - 2 * 0.45) / 3;
  steps.forEach(([n, t, b], i) => {
    const x = X0 + i * (cw + 0.45);
    card(s, x, 2.15, cw, 2.75);
    badge(s, x + 0.3, 2.35, n, AMBER, 0.5);
    text(s, t, { x: x + 0.3, y: 2.98, w: cw - 0.6, h: 0.4, fontFace: HEAD, fontSize: 17, bold: true, color: NAVY });
    text(s, b, { x: x + 0.3, y: 3.42, w: cw - 0.6, h: 1.4, fontSize: 12.5 });
    if (i < 2) text(s, "→", { x: x + cw + 0.05, y: 3.3, w: 0.35, h: 0.4, fontSize: 20, color: AMBER, align: "center", bold: true });
  });
  card(s, X0, 5.1, CW, 1.65, NAVY, NAVY);
  text(s, "ALTERNATIVES WE TRIED AND REJECTED", { x: X0 + 0.3, y: 5.25, w: 10, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 2 });
  text(s, [
    { text: "Matching on past spend (our submitted method). ", options: { bold: true, color: WHITE } },
    { text: "Controls picked for a high past spend partly fell back later, and that fall looked like lift: campaign 13 had 4.38 with matching, −0.72 without.", options: { breakLine: true } },
    { text: "Before/after and forecasting models. ", options: { bold: true, color: WHITE } },
    { text: "Before/after credits the campaign with season and trend; a forecast answers prediction, not cause." },
  ], { x: X0 + 0.3, y: 5.6, w: CW - 0.6, h: 1.05, fontSize: 12.5, color: ICE, paraSpaceAfter: 4 });
}

// ---------------------------------------------------------------- 5. Checks
{
  const s = slide("LIGHT", "Method");
  header(s, "02 · Method & baseline", "We didn't just trust our own estimates, we tried to break them");
  const items = [
    ["Placebo test", `The same estimate on 2,000 fake treated groups per campaign. Lift beyond the noise: campaigns ${D.rows.filter((r) => r.lift_detected).map((r) => r.c).sort((a, b) => a - b).join(" and ")}; only 19 after the correction.`],
    ["Pre-trend test", `Did the groups already drift apart in the windows before the baseline? Campaign ${D.rows.filter((r) => r.pretrend === false).map((r) => r.c).join(", ")} fails and is not trusted.`],
    ["Held-out half", `Top 3 picked on one half of households promised ${fmt(D.ws.ranking, 2)}; the other half gave ${fmt(D.ws.held, 2)} $ per household-week.`],
    ["Spend level", `The estimate adjusted for each household's earlier spend agrees with the plain one (correlation ${D.corr_adj.toFixed(3)}).`],
  ];
  const cw = (CW - 3 * 0.25) / 4;
  items.forEach(([t, b], i) => {
    const x = X0 + i * (cw + 0.25);
    card(s, x, 1.6, cw, 1.95);
    badge(s, x + 0.25, 1.78, String(i + 1));
    text(s, t, { x: x + 0.8, y: 1.83, w: cw - 0.95, h: 0.35, fontSize: 14, bold: true, color: NAVY });
    text(s, b, { x: x + 0.25, y: 2.35, w: cw - 0.45, h: 1.1, fontSize: 12 });
  });
  fig(s, "fig_placebo_distribution.png", X0 + 0.55, 3.75, 11.0, 11.0 / 3.753, "Placebo null and estimate for campaigns 8, 13 and 18");
  s.addNotes("The red line is each campaign's estimate divided by its standard error; the grey bars are the same statistic on fake treated groups. For the three largest campaigns the estimate sits inside the noise.");
}

// ---------------------------------------------------------------- 6. Verdicts
{
  const s = slide("LIGHT", "Findings");
  header(s, "03 · Findings", "One verdict per campaign, not just a sales-lift ranking");
  const V = (k) => D.verdicts[k] || 0;
  s.addChart(pres.charts.BAR, [{ name: "Campaigns", labels: ["Confirmed profit", "Likely profit", "Inconclusive", "No detectable lift", "Fails pre-trend", "Not estimable", "Confirmed loss"], values: [V("Confirmed profit"), V("Likely profit"), V("Inconclusive"), V("No detectable lift"), V("Fails pre-trend test"), V("Not estimable"), V("Confirmed loss")] }], {
    x: X0, y: 1.6, w: 7.4, h: 5.1, barDir: "col", chartColors: [GREEN, "7FC49B", "6B7488", "9AA3B5", "C8B53A", "D5DAE3", RED], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 14, dataLabelColor: NAVY, dataLabelFontFace: BODY,
    catAxisLabelColor: TEXT, catAxisLabelFontSize: 12, catAxisLabelFontFace: BODY, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, varyColors: true,
  });
  card(s, 8.4, 1.6, 4.33, 5.1);
  text(s, "HOW TO READ THIS", { x: 8.7, y: 1.8, w: 3.8, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 2 });
  const legend = [
    ["Confirmed profit / loss", `Profit interval excludes 0, and it holds after a correction for testing ${nTested} campaigns`, GREEN],
    ["Likely profit", "Interval excludes 0 with a lift beyond noise, but not after the correction", "7FC49B"],
    ["Inconclusive", "A lift beyond noise, but a profit interval that includes 0", "6B7488"],
    ["No detectable lift", "The lift is inside the placebo noise", "9AA3B5"],
    ["Fails pre-trend", "Groups already drifted apart before the start", "C8B53A"],
    ["Not estimable", "Fewer than 10 targeted households without another campaign", "D5DAE3"],
  ];
  legend.forEach(([t, b, col], i) => {
    const y = 2.2 + i * 0.74;
    s.addShape(pres.shapes.RECTANGLE, { x: 8.7, y: y + 0.05, w: 0.18, h: 0.18, fill: { color: col }, line: { color: col } });
    text(s, t, { x: 9.0, y, w: 3.5, h: 0.3, fontSize: 13, bold: true, color: NAVY });
    text(s, b, { x: 9.0, y: y + 0.28, w: 3.5, h: 0.42, fontSize: 10.5, color: MUTED });
  });
}

// ---------------------------------------------------------------- 7. Ranked by profit
{
  const s = slide("LIGHT", "Findings");
  header(s, "03 · Findings", "Ranked by profit, with uncertainty shown, not hidden");
  fig(s, "fig_leaderboard_top_bottom.png", X0, 1.6, 7.0, 7.0 / 1.816, "Profit per household-week of the 13 measured campaigns with 95% intervals");
  text(s, "Profit in $ per measured household per week; bars are 95% bootstrap intervals.", { x: X0, y: 5.55, w: 7, h: 0.3, fontSize: 11, italic: true, color: MUTED });
  const top = [["Campaign", "$/HH-week", "95% CI", "Total $"]].concat([19, 29, 13, 8, 18].map((c) => { const r = row(c); return [String(c), fmt(r.p), ci(r.lo, r.hi), fmt(r.tot, 0)]; }));
  const opts = { x: 7.9, y: 1.95, w: 4.83, colW: [1.0, 1.0, 1.63, 1.2], fontFace: BODY, fontSize: 12, color: TEXT, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle", rowH: 0.36 };
  text(s, "HIGHEST PROFIT, AND THE THREE LARGEST CAMPAIGNS", { x: 7.9, y: 1.6, w: 4.83, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 1 });
  s.addTable(top.map((r, i) => r.map((v) => ({ text: v, options: i === 0 ? { bold: true, color: WHITE, fill: { color: NAVY } } : (r[0] === "19" ? { fill: { color: PALE_GREEN } } : {}) }))), opts);
  card(s, 7.9, 4.35, 4.83, 1.95);
  text(s, [
    { text: "Totals ", options: { bold: true, color: NAVY } },
    { text: `are per-week profit times the households measured and the weeks of the campaign. The three largest campaigns (8, 13, 18) are near zero or below, and every interval includes 0. Campaign 4's lift is beyond noise, but its profit interval (${ci(c4.lo, c4.hi)}) includes 0.` },
  ], { x: 8.15, y: 4.5, w: 4.35, h: 1.7, fontSize: 12 });
}

// ---------------------------------------------------------------- 8. Overlap
{
  const s = slide("LIGHT", "What was not obvious");
  header(s, "04 · What was not obvious", "Most campaigns cannot be measured at all");
  const ne = D.not_est.filter((r) => r.tgt >= 60);
  s.addChart(pres.charts.BAR, [
    { name: "Targeted households", labels: ne.map((r) => `Campaign ${r.c}`), values: ne.map((r) => r.tgt) },
    { name: "Without another campaign in the same weeks", labels: ne.map((r) => `Campaign ${r.c}`), values: ne.map((r) => r.n) },
  ], {
    x: X0, y: 1.55, w: 7.6, h: 5.2, barDir: "bar", barGrouping: "clustered", chartColors: ["AEB8CC", AMBER], showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 9, dataLabelColor: TEXT, dataLabelFontFace: BODY,
    catAxisLabelColor: TEXT, catAxisLabelFontSize: 10, catAxisLabelFontFace: BODY, catAxisOrientation: "maxMin", valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", legendFontSize: 11, legendFontFace: BODY, legendColor: TEXT,
  });
  card(s, 8.55, 1.6, 4.18, 5.1);
  s.addText(String(D.not_est.length), { x: 8.85, y: 1.75, w: 3.6, h: 0.9, fontFace: HEAD, fontSize: 46, bold: true, color: AMBER, margin: 0, isTextBox: true });
  text(s, "OF 30 CAMPAIGNS CANNOT BE MEASURED", { x: 8.85, y: 2.65, w: 3.6, h: 0.3, fontSize: 11, bold: true, color: NAVY, charSpacing: 1 });
  text(s, "Nearly every household they targeted also had another campaign in the same weeks or in the baseline before them. Two overlapping campaigns move the same household's spend, and no comparison can tell their effects apart.", { x: 8.85, y: 3.1, w: 3.6, h: 1.8, fontSize: 12.5 });
  text(s, [{ text: "So the first fix is not a better discount. ", options: { bold: true, color: NAVY } }, { text: "It is to stop overlapping campaigns on the same households, so that each one can be measured." }], { x: 8.85, y: 5.0, w: 3.6, h: 1.5, fontSize: 12.5 });
  s.addNotes("Campaigns with fewer than 60 targeted households (1, 3, 15, 27, 28) are left off the chart; they are not estimable either.");
}

// ---------------------------------------------------------------- 9. Fake dates
{
  const s = slide("LIGHT", "What was not obvious");
  header(s, "04 · What was not obvious", "The post-campaign dip shows up when no campaign ran");
  fig(s, "fig_post_window_campaign_8.png", X0, 1.6, 7.0, 7.0 / 1.816, "Category spend per household before, during and after campaign 8, treated and control");
  text(s, "Campaign 8, the largest with a full window after it: treated households show no clear dip against controls.", { x: X0, y: 5.5, w: 7, h: 0.5, fontSize: 11, italic: true, color: MUTED });
  const t = [["Campaign", "Change after campaign", "Same test, fake date"]].concat([8, 13, 18].map((c) => [String(c), fmt(D.fake.post[c].real), fmt(D.fake.post[c].fake)]));
  text(s, "CATEGORY SPEND, $ PER HOUSEHOLD-WEEK", { x: 7.9, y: 1.6, w: 4.83, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 1 });
  s.addTable(t.map((r, i) => r.map((v) => ({ text: v, options: i === 0 ? { bold: true, color: WHITE, fill: { color: NAVY } } : {} }))), { x: 7.9, y: 1.95, w: 4.83, colW: [1.1, 1.85, 1.88], fontFace: BODY, fontSize: 12, color: TEXT, border: { type: "solid", color: LINE, pt: 0.75 }, rowH: 0.38 });
  card(s, 7.9, 3.75, 4.83, 2.55);
  text(s, [
    { text: "A dip after a campaign looks like demand pulled forward. ", options: { bold: true, color: NAVY } },
    { text: `But none of the ${D.fake.post_measured} measured is beyond noise, and the same comparison at fake dates, when nothing ran, finds changes as large (campaign 18: ${fmt(D.fake.post[18].fake)}). It fails there in ${D.fake.post_fail.length} of the ${D.fake.post_tested} campaigns where it can run; the rest-of-category change in ${D.fake.rival_fail.length} of ${D.fake.rival_tested}. Heavy and light shoppers drift apart over a few months, so both are reported, not counted in profit.` },
  ], { x: 8.15, y: 3.9, w: 4.35, h: 2.3, fontSize: 12.5 });
  s.addNotes("This replaces the submitted slide that read a dip for campaign 18 as pulled-forward demand. That curve summed all households; treated against control households there is no dip.");
}

// ---------------------------------------------------------------- 10. Break-even
{
  const s = slide("LIGHT", "What was not obvious");
  header(s, "04 · What was not obvious", "Some campaigns had a bar to clear before we modeled anything");
  fig(s, "fig_breakeven_kappa.png", X0, 1.55, 5.2, 5.2 / 1.001, "Break-even share of extra units per campaign");
  card(s, 6.2, 1.6, 6.53, 1.25, "EEF1F6");
  s.addText("κ* = R ÷ (mₛ − L)", { x: 6.5, y: 1.75, w: 6, h: 0.45, fontFace: HEAD, fontSize: 20, bold: true, color: NAVY, margin: 0, isTextBox: true });
  text(s, "R: coupon discount the retailer pays; mₛ: margin on the shelf price; L: loyalty discount. All as shares of the shelf price.", { x: 6.5, y: 2.22, w: 6, h: 0.55, fontSize: 11.5, color: MUTED });
  text(s, "The share of coupon units that must be extra purchases for the retailer's margin to pay for its part of the discount. Arithmetic only: known before any estimate.", { x: 6.2, y: 3.05, w: 6.53, h: 0.75, fontSize: 13 });
  const pts = [
    [`${D.zero_cost.length} campaigns cost the retailer nothing`, `Manufacturers pay their whole coupon back, so any extra sale adds margin. Campaign 19 is one of them.`],
    ["Manufacturer coupons are not a cost", "The submitted deck charged them to the retailer. Only the loyalty discount, the retailer's match and coupons on its own brand count."],
    [`Campaigns ${D.by_design.map((r) => r.c).join(" and ")} cannot pay back`, `Even if every unit were extra. But this rests on ${D.by_design.map((r) => r.units).join(" and ")} redeemed coupon units, too few to act on.`],
  ];
  pts.forEach(([t, b], i) => {
    const y = 3.95 + i * 0.95;
    badge(s, 6.2, y + 0.05, String(i + 1), i === 2 ? RED : AMBER, 0.38);
    text(s, t, { x: 6.75, y, w: 5.95, h: 0.3, fontSize: 13.5, bold: true, color: NAVY });
    text(s, b, { x: 6.75, y: y + 0.32, w: 5.95, h: 0.55, fontSize: 12 });
  });
}

// ---------------------------------------------------------------- 11. Patterns
{
  const s = slide("LIGHT", "What was not obvious");
  header(s, "04 · What was not obvious", "No kind of campaign, channel or buyer does better");
  fig(s, "fig_pattern_segments.png", X0, 1.5, CW, CW / 5.719, "Pooled profit by segment for type, coupon depth, department, duration and the rise in display and mailer support");
  const names = { CAMPAIGN_TYPE: "Campaign type", DISCOUNT_DEPTH_BIN: "Coupon depth", DOMINANT_DEPARTMENT: "Department", DURATION_BIN: "Duration", IN_STORE_SUPPORT_BIN: "Display & mailer" };
  const cw = (CW - 4 * 0.2) / 5;
  D.tests.forEach((t, i) => {
    const x = X0 + i * (cw + 0.2);
    card(s, x, 3.8, cw, 1.15);
    text(s, names[t.dim].toUpperCase(), { x: x + 0.2, y: 3.93, w: cw - 0.4, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 1 });
    text(s, `Holm p = ${t.pph.toFixed(2)}`, { x: x + 0.2, y: 4.23, w: cw - 0.4, h: 0.4, fontFace: HEAD, fontSize: 17, bold: true, color: NAVY });
    text(s, `profit; uncorrected ${t.pp.toFixed(2)}`, { x: x + 0.2, y: 4.62, w: cw - 0.4, h: 0.25, fontSize: 10.5, color: MUTED });
  });
  text(s, [
    { text: `Pooled over the ${D.pooled.n} campaigns that pass the pre-trend test: `, options: { bold: true, color: NAVY } },
    { text: `profit ${fmt(D.pooled.p, 3)} $ per household-week (95% CI ${ci(D.pooled.lo, D.pooled.hi, 3)}). With five dimensions tested, one can clear 0.05 by chance, so the p-values are Holm-corrected. None separates its segments. The closest is the channel: a larger rise in display and mailer support pooled ${fmt(D.channel.more, 3)}, the rest ${fmt(D.channel.less, 3)} (Holm p ${D.channel.holm.toFixed(2)}).`, options: { breakLine: true } },
    { text: "Lighter and heavier buyers: ", options: { bold: true, color: NAVY } },
    { text: `within ${D.buyers.n} campaigns, heavier buyers of the coupon products earned ${fmt(D.buyers.diff, 3)} $ per household-week more (SE ${fmt(D.buyers.se, 3)}, p ${D.buyers.p.toFixed(2)}): no group to target. The submitted deck recommended Drug GM, shallow and long campaigns; that came from the best of losing segments.` },
  ], { x: X0, y: 5.15, w: CW, h: 1.65, fontSize: 12, paraSpaceAfter: 6 });
}

// ---------------------------------------------------------------- 12. Recommendation
{
  const s = slide("DARK", "Recommendation");
  header(s, "05 · Recommendation", "The next campaign: a test of campaign 19, not a roll-out", true);
  const cards = [
    ["MECHANIC", D.profile.type, "as in campaign 19"],
    ["PRODUCTS", "Drug GM", "where most of its coupons were"],
    ["DEPTH", `${Math.round(D.profile.depth * 100)}% off shelf price`, `retailer pays ${Math.round(D.profile.rdepth * 100)}% of it`],
    ["DURATION", `${D.profile.days} days`, "as in campaign 19"],
  ];
  const cw = (CW - 3 * 0.25) / 4;
  cards.forEach(([k, v, sub], i) => {
    const x = X0 + i * (cw + 0.25);
    card(s, x, 1.65, cw, 1.65, NAVY2, "2A3D5C");
    badge(s, x + 0.25, 1.85, String(i + 1));
    text(s, k, { x: x + 0.25, y: 2.4, w: cw - 0.5, h: 0.25, fontSize: 11, bold: true, color: SOFT, charSpacing: 2 });
    text(s, v, { x: x + 0.25, y: 2.65, w: cw - 0.5, h: 0.35, fontFace: HEAD, fontSize: 16, bold: true, color: WHITE });
    text(s, sub, { x: x + 0.25, y: 2.98, w: cw - 0.5, h: 0.25, fontSize: 11, color: AMBER2 });
  });
  card(s, X0, 3.55, CW, 2.75, NAVY2, "2A3D5C");
  text(s, "WHY A TEST, AND NOT A ROLL-OUT", { x: X0 + 0.3, y: 3.72, w: 10, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 2 });
  text(s, [
    { text: `Its profit rests on ${c19.n} households. `, options: { bold: true, color: WHITE } },
    { text: `Campaign 19 made ${fmt(c19.p)} $ per household-week (95% CI ${ci(c19.lo, c19.hi)}); lift and profit hold after a correction for testing ${nTested} campaigns (Holm p ${c19.hl.toFixed(3)} and ${c19.hp.toFixed(3)}), with a baseline of 4, 8 or 12 weeks. But ${D.c19.buyers} of the ${c19.n} households bought the products and ${c19.redeemed} redeemed a coupon.`, options: { breakLine: true } },
    { text: "Expect less than its own estimate. ", options: { bold: true, color: WHITE } },
    { text: `A campaign picked as best does worse on a new run. On households that played no part in picking the best three, they gave ${fmt(D.ws.profit, 3)} $ per household-week (SE ${fmt(D.ws.profit_se, 3)}).`, options: { breakLine: true } },
    { text: "It costs the retailer little to try. ", options: { bold: true, color: WHITE } },
    { text: "The manufacturer pays the whole coupon, so the retailer's risk is the test itself, not the discount." },
  ], { x: X0 + 0.3, y: 4.08, w: CW - 0.6, h: 2.1, fontSize: 14, color: ICE, paraSpaceAfter: 8 });
}

// ---------------------------------------------------------------- 13. Stop and holdout
{
  const s = slide("LIGHT", "Recommendation");
  header(s, "05 · Recommendation", "What to stop, and how big the test must be");
  const cw = (CW - 0.35) / 2;
  card(s, X0, 1.6, cw, 5.1, PALE_RED, "F2D3D0");
  badge(s, X0 + 0.3, 1.8, "✕", RED);
  text(s, "STOP DOING", { x: X0 + 0.85, y: 1.87, w: 4, h: 0.3, fontSize: 13, bold: true, color: RED, charSpacing: 2 });
  const stops = [
    ["Overlapping campaigns on the same households", `${D.not_est.length} of 30 campaigns cannot be measured because of them. Neither group in a test should get another campaign in the baseline weeks or during.`],
    ["Reading a dip after a campaign as pulled-forward demand", "It appears at fake dates too. Only a holdout that runs past the campaign can measure it."],
    ["Ranking campaigns by their own best estimate", "Expect what the held-out half shows, not what selected the winner."],
  ];
  stops.forEach(([t, b], i) => {
    const y = 2.45 + i * 1.4;
    text(s, t, { x: X0 + 0.35, y, w: cw - 0.7, h: 0.35, fontSize: 14, bold: true, color: NAVY });
    text(s, b, { x: X0 + 0.35, y: y + 0.38, w: cw - 0.7, h: 0.9, fontSize: 12 });
  });
  const x2 = X0 + cw + 0.35;
  card(s, x2, 1.6, cw, 5.1, PALE_GREEN, "CFE6D7");
  badge(s, x2 + 0.3, 1.8, "↗", GREEN);
  text(s, "HOLDOUT DESIGN", { x: x2 + 0.85, y: 1.87, w: 4, h: 0.3, fontSize: 13, bold: true, color: GREEN, charSpacing: 2 });
  text(s, `Hold out 20% of targeted households at random. To detect ${fmt(D.profile.exp, 3)} $ per household-week with 80% power at the 5% level:`, { x: x2 + 0.35, y: 2.45, w: cw - 0.7, h: 0.7, fontSize: 12.5 });
  const t = [["Spread taken from", "Targeted", "Held out"]].concat(D.hold.map((h) => [h.basis, h.n.toLocaleString("en-US"), h.held.toLocaleString("en-US")]));
  s.addTable(t.map((r, i) => r.map((v) => ({ text: v, options: i === 0 ? { bold: true, color: WHITE, fill: { color: GREEN } } : { fill: { color: WHITE } } }))), { x: x2 + 0.35, y: 3.25, w: cw - 0.7, colW: [2.6, 1.4, (cw - 0.7) - 4.0], fontFace: BODY, fontSize: 12, color: TEXT, border: { type: "solid", color: "CFE6D7", pt: 0.75 }, rowH: 0.38 });
  text(s, `Campaign 19 targeted only ${c19.tgt} households. A real test needs thousands, and TypeA campaigns, whose spend varies far more, would need over ${(Math.floor(D.hold.find((h) => h.basis.startsWith("TypeA")).n / 10000) * 10000).toLocaleString("en-US")}.`, { x: x2 + 0.35, y: 5.0, w: cw - 0.7, h: 1.0, fontSize: 12.5 });
}

// ---------------------------------------------------------------- 14. Limitations
{
  const s = slide("LIGHT", "Limitations");
  header(s, "06 · Limitations", "What this analysis cannot support");
  const lim = [
    ["Gross margin is assumed at 30%", "No cost of goods in the data. The notebook also shows 20% and 40%, and the break-even share each campaign needs."],
    ["Cannibalization is reported, not counted", "We could not separate it from drift between heavy and light shoppers: the same changes appear at fake dates. Campaign 7's category fell, but among heavy buyers, and controls who bought as much fell too."],
    ["Parallel trends are checked, not proven", "The pre-trend test shows that groups moved together before the baseline; it cannot prove they would have after."],
    ["Totals cover the households measured", "Targeted households with another campaign in the same weeks are left out; their change mixes two campaigns."],
    ["Display and mailer: checked, not randomized", `They changed nearly alike for both groups (within ${D.instore.max_gap_pp.toFixed(1)} percentage points) and move each lift by at most ${D.instore.max_shift.toFixed(1)} SE. Fixed costs, free goods and stockouts are not in the data.`],
    ["Small samples", `Campaign 19 rests on ${c19.n} households, and ${D.not_est.length} campaigns have fewer than 10. Shrinkage and the Holm correction guard against chance, not against too little data.`],
  ];
  const cw = (CW - 0.3) / 2;
  lim.forEach(([t, b], i) => {
    const x = X0 + (i % 2) * (cw + 0.3), y = 1.6 + Math.floor(i / 2) * 1.72;
    card(s, x, y, cw, 1.52);
    badge(s, x + 0.25, y + 0.22, "!", AMBER, 0.38);
    text(s, t, { x: x + 0.8, y: y + 0.24, w: cw - 1.0, h: 0.35, fontSize: 14, bold: true, color: NAVY });
    text(s, b, { x: x + 0.8, y: y + 0.62, w: cw - 1.0, h: 0.85, fontSize: 12 });
  });
}

// ---------------------------------------------------------------- 15. Questions
{
  const s = slide("DARK", "Limitations");
  s.addShape(pres.shapes.OVAL, { x: -1.2, y: -1.4, w: 4.2, h: 4.2, fill: { color: NAVY2 }, line: { color: NAVY2 } });
  badge(s, 0.9, 3.0, "?", AMBER, 0.6);
  s.addText("Questions", { x: 0.9, y: 3.8, w: 8, h: 0.9, fontFace: HEAD, fontSize: 40, bold: true, color: WHITE, margin: 0, isTextBox: true });
  text(s, `${nTested} campaigns measured · 1 confirmed profit, on ${c19.n} households · 0 losses beyond chance · one test to run next`, { x: 0.9, y: 4.75, w: 11, h: 0.4, fontSize: 14, italic: true, color: ICE });
  text(s, "Appendix: method, formulas, assumptions, what changed since the hackathon, full leaderboard.", { x: 0.9, y: 5.25, w: 11, h: 0.4, fontSize: 12, color: SOFT });
}

// ---------------------------------------------------------------- Appendix
const TABLE = { fontFace: BODY, fontSize: 11, color: TEXT, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle" };
const head = (r) => r.map((v) => ({ text: v, options: { bold: true, color: WHITE, fill: { color: NAVY } } }));
{
  const s = slide("DARK", "Appendix");
  text(s, "APPENDIX", { x: 0.9, y: 2.9, w: 6, h: 0.3, fontSize: 12, bold: true, color: AMBER, charSpacing: 3 });
  s.addText("Reference material", { x: 0.9, y: 3.25, w: 10, h: 0.8, fontFace: HEAD, fontSize: 34, bold: true, color: WHITE, margin: 0, isTextBox: true });
  text(s, "The method funnel, every formula used, the assumptions, what changed since the hackathon, and the full campaign leaderboard. The code and all tables: github.com/mahditaati/retail-promotion-causal-analysis", { x: 0.9, y: 4.15, w: 10.5, h: 0.8, fontSize: 13, color: ICE });
}
{
  const s = slide("LIGHT", "Appendix");
  header(s, "Appendix · A1", "The method funnel: what each stage protects against");
  const t = [
    ["Stage", "What it does", "What it protects against"],
    ["Data audit", "Checks the 2.6M-row transaction file; 1% of rows (mostly fuel) carry almost all units", "Using raw quantity as a volume measure"],
    ["Treatment", "Campaign assignment, never coupon redemption", "Crediting the campaign with what keen shoppers do anyway"],
    ["Outcomes", "Spend on the promoted products and their category, before, during and after; windows cut at the last day of data", "Comparing unlike quantities or periods"],
    ["DiD per campaign", "Targeted vs all clean non-targeted households, from a baseline as long as the repurchase gap; overlaps left out", "Season and trend; two campaigns mixed in one change"],
    ["Empirical Bayes", "Each estimate pulled toward its campaign type's mean", "Small campaigns ranking high by chance"],
    ["Placebo test", "2,000 fake treated groups per campaign, on estimate / SE", "Reading noise as a lift"],
    ["Pre-trend test", "Gap in the windows before the baseline vs placebo; rest-of-category and post-window terms at fake dates", "Groups that were already drifting apart"],
    ["Held-out half", "Rank on half A, re-estimate the top 3 on half B", "The winner's curse"],
    ["Bootstrap + Fieller", "Households resampled for profit intervals; ROI only where its cost is clearly above 0", "A precise-looking number with no uncertainty"],
    ["Holm correction", `Across the ${nTested} campaigns for a verdict, the 5 pattern dimensions, the buyer groups`, "One of many tests clearing 0 by chance"],
  ];
  s.addTable([head(t[0])].concat(t.slice(1)), Object.assign({ x: X0, y: 1.55, w: CW, colW: [2.1, 5.3, 4.73], rowH: 0.45 }, TABLE));
}
{
  const s = slide("LIGHT", "Appendix");
  header(s, "Appendix · A2", "Formula reference");
  const f = [
    ["Difference-in-differences", "DiD = [mean change (treated) − mean change (control)] ÷ weeks", "Change = campaign spend − baseline: the products' 75th-percentile repurchase gap before the start (4-12 weeks), scaled to the campaign's length."],
    ["Profit per household-week", "profit = mₛ · DiD(shelf spend) − DiD(retailer-paid discounts)", "mₛ = 1 − (1 − m) · retailer's take as a share of shelf price; m = 30% assumed."],
    ["Break-even share", "κ* = R ÷ (mₛ − L)", "R: retailer-paid coupon discount; L: loyalty discount; both as shares of shelf price."],
    ["Empirical-Bayes shrinkage", "shrunk = λ·y + (1 − λ)·ȳ,  λ = τ² ÷ (τ² + SE²)", "τ²: DerSimonian-Laird between-campaign variance within a type."],
    ["Placebo p-value", "p = 2 · min(share of fake t ≥ t, share ≤ t)", "t = estimate ÷ SE; the estimate counts as one of the 2,000 draws."],
    ["Holm correction", "p₍ᵢ₎ · (n − i + 1), kept non-decreasing", `n = ${nTested} campaigns with their own estimate; 5 pattern dimensions.`],
  ];
  const cw = (CW - 0.3) / 2;
  f.forEach(([t, formula, b], i) => {
    const x = X0 + (i % 2) * (cw + 0.3), y = 1.55 + Math.floor(i / 2) * 1.75;
    card(s, x, y, cw, 1.55);
    text(s, t, { x: x + 0.3, y: y + 0.18, w: cw - 0.6, h: 0.3, fontSize: 13.5, bold: true, color: NAVY });
    text(s, formula, { x: x + 0.3, y: y + 0.55, w: cw - 0.6, h: 0.4, fontFace: "Cambria Math", fontSize: 13, color: AMBER });
    text(s, b, { x: x + 0.3, y: y + 1.0, w: cw - 0.6, h: 0.45, fontSize: 11, color: MUTED });
  });
}
{
  const s = slide("LIGHT", "Appendix");
  header(s, "Appendix · A3", "Assumptions, and what changes if they're wrong");
  const t = [
    ["Assumption", "Why it was made", "If it is wrong"],
    ["Gross margin 30% of what the retailer takes in", "No cost of goods in the data", "Profit scales with it; the break-even share shows the margin each campaign must beat"],
    ["Parallel trends between targeted and other households", "Needed by any DiD; checked on the windows before the baseline", `Lifts are biased; campaign ${D.rows.filter((r) => r.pretrend === false).map((r) => r.c).join(", ")} fails the check`],
    ["Baseline as long as the products' repurchase gap", "A shorter one records whether a purchase fell in it, and catches dips that targeting picked", "Rerun with 4, 8, 12 weeks: campaign 19 holds at all three; 4 and 26 clear the bar only at another length"],
    ["Overlapping households left out", "A single DiD cannot separate two campaigns", "Totals cover only the households measured"],
    ["Manufacturer coupons are paid back", "The dataset guide: SALES_VALUE is what the retailer receives", "If not, costs of the 8 zero-cost campaigns, campaign 19 among them, are too low"],
    ["Treatment = assignment, not redemption", "Redemption is chosen by the household", "Counting redeemers only would overstate the effect"],
  ];
  s.addTable([head(t[0])].concat(t.slice(1)), Object.assign({ x: X0, y: 1.55, w: CW, colW: [3.6, 3.9, 4.63], rowH: 0.62 }, TABLE));
}
{
  const s = slide("LIGHT", "Appendix");
  header(s, "Appendix · A4", "What changed since the hackathon");
  const t = [
    ["", "Submitted deck", "This deck"],
    ["Profitable campaigns", "5 confirmed (5, 22, 29, 17, 20)", `1 confirmed (19), on ${c19.n} households`],
    ["Loss-making campaigns", "3 confirmed (11, 2, 10)", "None beyond chance"],
    ["Campaign 18's sales lift", "15.15 $ per household-week", `${fmt(row(18).lift)} shrunk; its own DiD ${fmt(row(18).did)}`],
    ["Recommendation", "Shallow, Drug GM, long campaigns", "A randomized re-test of campaign 19"],
    ["Profit", "Gross profit, called net", "Retailer margin minus the discounts it pays"],
  ];
  s.addTable([head(t[0])].concat(t.slice(1)), Object.assign({ x: X0, y: 1.55, w: 6.6, colW: [2.0, 2.3, 2.3], rowH: 0.5 }, TABLE));
  card(s, 7.55, 1.55, 5.18, 3.35);
  text(s, "MAIN CORRECTIONS", { x: 7.85, y: 1.72, w: 4.6, h: 0.3, fontSize: 11, bold: true, color: AMBER, charSpacing: 2 });
  const fixes = [
    "The baseline measured whole-basket spend, the campaign window only the promoted products",
    "Treated households included those with overlapping campaigns",
    "Matching on past spend turned regression to the mean into lift",
    "The placebo verdict was inverted, and its noise too narrow",
    "Discounts were charged on extra units only; manufacturer coupons as a retailer cost",
    "Cannibalization was charged with the wrong sign, with no baseline",
  ];
  text(s, fixes.map((f, i) => ({ text: f, options: { bullet: true, breakLine: i < fixes.length - 1 } })), { x: 7.85, y: 2.1, w: 4.65, h: 2.7, fontSize: 12, paraSpaceAfter: 6 });
  text(s, "Full list with before/after numbers: docs/CHANGES_SINCE_HACKATHON.md in the repository.", { x: X0, y: 5.25, w: 6.6, h: 0.6, fontSize: 11.5, italic: true, color: MUTED });
}
{
  const s = slide("LIGHT", "Appendix");
  header(s, "Appendix · A5", "Full campaign leaderboard");
  const t = [["Campaign", "Type", "Measured of targeted", "Sales lift, shrunk", "Profit $/HH-week (95% CI)", "Total $ (95% CI)", "Verdict"]]
    .concat(D.rows.map((r) => [String(r.c), r.type, `${r.n} of ${r.tgt.toLocaleString("en-US")}`, fmt(r.lift), `${fmt(r.p)} (${ci(r.lo, r.hi)})`, `${fmt(r.tot, 0)} (${ci(r.tlo, r.thi, 0)})`, r.v]));
  s.addTable([head(t[0])].concat(t.slice(1).map((r) => r.map((v) => ({ text: v, options: r[6] === "Confirmed profit" ? { fill: { color: PALE_GREEN } } : {} })))),
    Object.assign({ x: X0, y: 1.5, w: CW, colW: [1.0, 0.8, 1.75, 1.35, 2.5, 2.6, 2.13], rowH: 0.3, fontSize: 10.5 }, { fontFace: BODY, color: TEXT, border: { type: "solid", color: LINE, pt: 0.75 }, valign: "middle" }));
  text(s, [{ text: "Not estimable (measured of targeted): ", options: { bold: true, color: NAVY } }, { text: D.not_est.slice().sort((a, b) => a.c - b.c).map((r) => `${r.c} (${r.n} of ${r.tgt})`).join(", ") }], { x: X0, y: 6.25, w: CW, h: 0.6, fontSize: 10.5 });
}

pres.writeFile({ fileName: outPath }).then((f) => console.log("wrote", f));
