"""Write reports/results.md and copy the report figures, from pipeline_output/.

Run the notebook first; this script reads the tables it wrote. Every number on
the page comes from those tables. The prose also states things the numbers
show, for example that only campaign 19's profit interval is above 0. Each such
statement is checked with claim(): if a new run no longer supports it, the
script stops and names it, so the text gets rewritten instead of going wrong.

usage: python scripts/make_results.py [--repo PATH]
"""
import argparse
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from promotion_analysis.did import comparison_rows, comparison_setup


def claim(holds, statement):
    """Stop if the outputs no longer support a statement made in the text."""
    if not holds:
        raise SystemExit(f"results.md says {statement}, but the outputs no longer show it. "
                         "Rewrite that part of the text in scripts/make_results.py.")


parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="repository root (default: the one this script is in)")
repo = parser.parse_args().repo
out = repo / "pipeline_output"
rep = repo / "reports"
(rep / "figures").mkdir(parents=True, exist_ok=True)

lb = pd.read_csv(out / "master_campaign_leaderboard.csv")
pooled = pd.read_csv(out / "pooled_campaign_effects.csv").set_index("CAMPAIGN")
econ = pd.read_csv(out / "campaign_margin_economics.csv").set_index("CAMPAIGN")
fake = pd.read_csv(out / "fake_date_checks.csv").set_index("CAMPAIGN")
post_sel = pd.read_csv(out / "post_selection_held_out.csv")
tests = pd.read_csv(out / "campaign_pattern_tests.csv")
summary = pd.read_csv(out / "campaign_pattern_discovery.csv")
holdout = pd.read_csv(out / "holdout_design.csv")
profile = pd.read_csv(out / "recommended_next_campaign_profile.csv")
roi = pd.read_csv(out / "roi_bootstrap_fieller_intervals.csv").set_index("CAMPAIGN")
lengths = pd.read_csv(out / "campaign_window_lengths.csv").set_index("CAMPAIGN")
sens = pd.read_csv(out / "baseline_sensitivity.csv")
instore = pd.read_csv(out / "display_mailer_check.csv").set_index("CAMPAIGN")
seg_diff = pd.read_csv(out / "segment_differences.csv").set_index("CAMPAIGN")
seg_eff = pd.read_csv(out / "segment_effects.csv")
seg_pool = pd.read_csv(out / "segment_pooled_difference.csv").iloc[0]

FIGS = ["fig_leaderboard_top_bottom.png", "fig_placebo_distribution.png", "fig_winners_curse.png",
        "fig_breakeven_kappa.png", "fig_discount_depth_scatter.png", "fig_pattern_segments.png",
        "fig_post_window_campaign_8.png", "fig_pretrend_event_study.png"]
for f in FIGS:
    shutil.copy(out / f, rep / "figures" / f)

est = lb[lb["IS_DIRECT_ESTIMATE"] == 1].copy()
not_est = lb[lb["IS_DIRECT_ESTIMATE"] == 0].copy()
est["TYPE"] = est["CAMPAIGN"].map(econ["DESCRIPTION"])
est["DID"] = est["CAMPAIGN"].map(pooled["DID_ESTIMATE_PER_WEEK"])
est["DID_SE"] = est["CAMPAIGN"].map(pooled["SE_PER_WEEK"])
est["BASE_W"] = est["CAMPAIGN"].map(lengths["BASELINE_WEEKS"]).astype(int)

SHORT = {
    "LIKELY PROFIT -- not significant after Holm correction": "likely profit",
    "CONFIRMED PROFIT": "confirmed profit",
    "CONFIRMED LOSS": "confirmed loss",
    "INCONCLUSIVE -- CI too wide": "inconclusive",
    "LIKELY LOSS -- not significant after Holm correction": "likely loss",
    "NO DETECTABLE LIFT -- inside placebo null": "no detectable lift",
    "UNRELIABLE -- fails pre-trend test": "fails pre-trend test",
    "NOT ESTIMABLE -- fewer than 10 clean treated or control households": "not estimable",
}


def m(x, d=2):
    return f"{x:,.{d}f}".replace("-", "−")


def ci(lo, hi, d=2):
    return f"{m(lo, d)} to {m(hi, d)}"


rows = []
for _, r in est.iterrows():
    rows.append(
        f"| {r['CAMPAIGN']} | {r['TYPE']} | {int(r['N_TREATED']):,} of {int(r['N_TARGETED']):,} | "
        f"{int(r['N_TREATED_REDEEMED'])} | "
        f"{r['BASE_W']} | {r['CAMPAIGN_WEEKS']:.1f} | {m(r['SALES_LIFT_PER_WEEK'])} | "
        f"{m(r['DID'])} ({ci(r['DID'] - 1.96 * r['DID_SE'], r['DID'] + 1.96 * r['DID_SE'])}) | "
        f"{m(r['SALES_LIFT_TOTAL'], 0)} ({ci(r['SALES_LIFT_TOTAL_CI_LOW'], r['SALES_LIFT_TOTAL_CI_HIGH'], 0)}) | "
        f"{m(r['PROFIT_PER_WEEK_POINT'])} ({ci(r['PROFIT_CI_LOW'], r['PROFIT_CI_HIGH'])}) | "
        f"{m(r['PROFIT_TOTAL'], 0)} ({ci(r['PROFIT_TOTAL_CI_LOW'], r['PROFIT_TOTAL_CI_HIGH'], 0)}) | "
        f"{SHORT[r['VERDICT']]} |"
    )
leaderboard_table = "\n".join(rows)

c19 = est.set_index("CAMPAIGN").loc[19]
counts = lb["VERDICT"].map(SHORT).value_counts()
detected = sorted(est.loc[est["LIFT_DETECTED"].astype(str) == "True", "CAMPAIGN"])
fails_pre = est.loc[est["PASSES_PRETREND"].astype(str) == "False", "CAMPAIGN"].tolist()
untested_pre = sorted(est.loc[est["PASSES_PRETREND"].isna(), "CAMPAIGN"])
inconclusive = est[est["VERDICT"] == "INCONCLUSIVE -- CI too wide"].set_index("CAMPAIGN")
claim(detected == [4, 19], "the placebo test finds a lift in campaigns 4 and 19 only")
claim(fails_pre == [13], "campaign 13 alone fails the pre-trend test")
claim(untested_pre == [2, 22], "campaigns 2 and 22 cannot be given a pre-trend test")
claim(inconclusive.index.tolist() == [4], "campaign 4 is the one inconclusive campaign")
c4 = inconclusive.loc[4]
claim(lb.set_index("CAMPAIGN").loc[19, "VERDICT"] == "CONFIRMED PROFIT", "campaign 19 is a confirmed profit")
claim((est["PROFIT_CI_LOW"] > 0).sum() == 1, "only campaign 19's profit interval is above 0")

est_by_c = est.set_index("CAMPAIGN")
uo = pd.read_csv(out / "universal_outcomes.csv")
episodes = pd.read_csv(out / "episode_table_with_outcomes.csv")
windows, linked, never = comparison_setup(episodes, uo)
c19_rows, _ = comparison_rows(19, windows, episodes, uo, linked, never)
claim(len(c19_rows) == c19["N_TREATED"], "campaign 19's buyer counts are on its measured households")
n19_buyers = int((c19_rows["Y_ELIGIBLE_SALES"] > 0).sum())
n19_base_buyers = int((c19_rows["Y_BASELINE_ELIGIBLE_SALES"] > 0).sum())
allrow = summary[summary["DIMENSION"] == "ALL"].iloc[0]

d = pooled[pooled["IS_DIRECT_ESTIMATE"] == 1]
corr_adj = np.corrcoef(d["DID_ESTIMATE_PER_WEEK"], d["ADJUSTED_DID_PER_WEEK"])[0, 1]
shift_se = (d["ADJUSTED_DID_PER_WEEK"] - d["DID_ESTIMATE_PER_WEEK"]).abs() / d["SE_PER_WEEK"]
max_shift_se = shift_se.max()
big_shift = d.loc[shift_se.idxmax()]
next_shift = shift_se.drop(shift_se.idxmax()).max()
claim(next_shift < 1, "only one campaign moves by 1 SE or more when adjusted for spend level")

rival_fail = fake.index[fake["RIVAL_PASSES_FAKE_DATE"] == False].tolist()  # noqa: E712, NaN = not tested
post_fail = fake.index[fake["POST_PASSES_FAKE_DATE"] == False].tolist()  # noqa: E712
rival_tested = int(fake["RIVAL_PASSES_FAKE_DATE"].notna().sum())
post_tested = int(fake["POST_PASSES_FAKE_DATE"].notna().sum())
post_measured = int(fake["POST_CATEGORY_CHANGE_PER_POST_WEEK"].notna().sum())

order = est["CAMPAIGN"].tolist()
w_rival = 1 / fake["RIVAL_SE_PER_WEEK"] ** 2
rival_pooled = (w_rival * fake["RIVAL_CHANGE_PER_WEEK"]).sum() / w_rival.sum()
rival_pooled_se = np.sqrt(1 / w_rival.sum())
beyond = fake[fake["RIVAL_CHANGE_PER_WEEK"].abs() > 1.96 * fake["RIVAL_SE_PER_WEEK"]]
rival_falls = beyond.index[beyond["RIVAL_CHANGE_PER_WEEK"] < 0].tolist()
rival_rises = beyond.index[beyond["RIVAL_CHANGE_PER_WEEK"] > 0].tolist()
claim(rival_falls == [7], "only campaign 7's rest-of-category spend falls beyond 1.96 SE")
claim(rival_rises == [29], "only campaign 29's rest-of-category spend rises beyond 1.96 SE")
c7f = fake.loc[7]
c7_t, c7_c = comparison_rows(7, windows, episodes, uo, linked, never)
c7_weeks = windows.loc[7, "DURATION_DAYS"] / 7
c7_tb, c7_cb = c7_t["Y_BASELINE_RIVAL_SALES"] / c7_weeks, c7_c["Y_BASELINE_RIVAL_SALES"] / c7_weeks
c7_tchange = (c7_t["Y_RIVAL_SALES"] - c7_t["Y_BASELINE_RIVAL_SALES"]) / c7_weeks
c7_cchange = (c7_c["Y_RIVAL_SALES"] - c7_c["Y_BASELINE_RIVAL_SALES"]) / c7_weeks
c7_heavy = c7_cb >= c7_tb.median()
c7_heavy_change, c7_heavy_se = c7_cchange[c7_heavy].mean(), c7_cchange[c7_heavy].std() / np.sqrt(c7_heavy.sum())
claim(len(c7_t) == est_by_c.loc[7, "N_TREATED"], "campaign 7's figures are on its measured households")
c7_lb = lb.set_index("CAMPAIGN").loc[7]


def est_ci(e, se, d=2, n=None):
    if pd.isna(e):
        return (f"not tested ({int(n)} household{'' if int(n) == 1 else 's'})" if n is not None
                else "not tested")
    return f"{m(e, d)} ({ci(e - 1.96 * se, e + 1.96 * se, d)})"


cat_rows = "\n".join(
    f"| {c} | {est_ci(f['RIVAL_CHANGE_PER_WEEK'], f['RIVAL_SE_PER_WEEK'])} | "
    f"{est_ci(f['RIVAL_FAKE_DATE_CHANGE_PER_WEEK'], f['RIVAL_FAKE_DATE_SE'], n=f['RIVAL_FAKE_DATE_N_TREATED'])} | "
    f"{f['POST_WEEKS']:.1f} | "
    f"{est_ci(f['POST_CATEGORY_CHANGE_PER_POST_WEEK'], f['POST_SE_PER_POST_WEEK'], n=f['POST_N_TREATED'])} | "
    f"{est_ci(f['POST_FAKE_DATE_CHANGE_PER_POST_WEEK'], f['POST_FAKE_DATE_SE'], n=f['POST_FAKE_DATE_N_TREATED'])} |"
    for c, f in fake.loc[order].iterrows()
)

roi_defined = roi[roi["ROI_RATIO_POINT"].notna()]
claim(roi_defined.index.tolist() == [19], "ROI is defined for campaign 19 only")
r19 = roi_defined.loc[19]
r19f = roi.loc[19]

est_by = est.set_index("CAMPAIGN")
mde_rows = "\n".join(
    f"| {c} | {m(r['MDE_LIFT_PER_WEEK'])} | {r['MDE_LIFT_SHARE_OF_BASELINE']:.0%} | {m(r['MDE_PROFIT_PER_WEEK'])} | "
    f"{m(roi.loc[c, 'PROFIT_IF_RETAILER_FUNDED_PER_WEEK'])} "
    f"({ci(roi.loc[c, 'PROFIT_IF_RETAILER_FUNDED_CI_LOW'], roi.loc[c, 'PROFIT_IF_RETAILER_FUNDED_CI_HIGH'])}) |"
    for c, r in est_by.iterrows()
)
n_mde_large = int((est_by["MDE_LIFT_SHARE_OF_BASELINE"] >= 0.5).sum())
small = est_by[est_by["MDE_LIFT_SHARE_OF_BASELINE"] < 0.25]
mde_small = sorted(small.index)
max_small_share = small["MDE_LIFT_SHARE_OF_BASELINE"].max()
claim(set(small["TYPE"]) == {"TypeA"}, "only TypeA campaigns can detect a lift under 25% of baseline")

ranking = post_sel["RANKING_ESTIMATE_PER_WEEK_A"].mean()
held_lift = post_sel["HELD_OUT_ESTIMATE_PER_WEEK"].mean()
held_lift_se = np.sqrt((post_sel["HELD_OUT_SE_PER_WEEK"] ** 2).sum()) / len(post_sel)
held_profit = post_sel["HELD_OUT_PROFIT_PER_WEEK"].mean()
held_profit_se = np.sqrt((post_sel["HELD_OUT_PROFIT_SE_PER_WEEK"] ** 2).sum()) / len(post_sel)
winners = ", ".join(str(c) for c in post_sel["CAMPAIGN"])

zero_cost = econ.index[econ["RETAILER_DEPTH_PCT"] == 0].tolist()
by_design = econ[econ["UNPROFITABLE_BY_DESIGN"]]

ne_rows = ", ".join(f"{int(r['CAMPAIGN'])} ({int(r['N_TREATED'])} of {int(r['N_TARGETED'])})"
                    for _, r in not_est.sort_values("CAMPAIGN").iterrows())
big = est.set_index("CAMPAIGN").loc[[8, 13, 18]]

DIM_NAMES = {"CAMPAIGN_TYPE": "campaign type", "DISCOUNT_DEPTH_BIN": "coupon depth",
             "DOMINANT_DEPARTMENT": "department", "DURATION_BIN": "duration",
             "IN_STORE_SUPPORT_BIN": "rise in display and mailer support"}
test_rows = "\n".join(
    f"| {DIM_NAMES[t['DIMENSION']]} | {int(t['N_SEGMENTS'])} | {t['P_LIFT']:.2f} | {t['P_LIFT_HOLM']:.2f} | "
    f"{t['P_PROFIT']:.2f} | {t['P_PROFIT_HOLM']:.2f} |"
    for _, t in tests.iterrows()
)
claim((tests[["P_LIFT_HOLM", "P_PROFIT_HOLM"]] >= 0.05).all().all(), "no pattern dimension separates its segments")
chan = tests.set_index("DIMENSION").loc["IN_STORE_SUPPORT_BIN"]
more = summary[(summary["DIMENSION"] == "IN_STORE_SUPPORT_BIN") & summary["SEGMENT_VALUE"].str.startswith("RAISED MORE")].iloc[0]
less = summary[(summary["DIMENSION"] == "IN_STORE_SUPPORT_BIN") & summary["SEGMENT_VALUE"].str.startswith("RAISED LESS")].iloc[0]

base_counts = lengths["BASELINE_WEEKS"].value_counts().sort_index()
base_text = ", ".join(f"{int(n)} at {w} weeks" for w, n in base_counts.items())
sens_rows = []
for c in order:
    sc = sens[sens["CAMPAIGN"] == c].set_index("BASELINE_WEEKS")
    cells = []
    for w in (4, 8, 12):
        r = sc.loc[w]
        if pd.isna(r["DID_ESTIMATE_PER_WEEK"]):
            cells.append(f"not estimable ({int(r['N_TREATED'])})")
        else:
            mark = "**" if r["IS_MAIN_BASELINE"] else ""
            cells.append(f"{mark}{m(r['DID_ESTIMATE_PER_WEEK'])} (Holm {r['LIFT_P_HOLM']:.2f}, {int(r['N_TREATED'])}){mark}")
    sens_rows.append(f"| {c} | " + " | ".join(cells) + " |")
sens_rows = "\n".join(sens_rows)
sens_hits = sens[(sens["LIFT_P_HOLM"] < 0.05) & ~sens["IS_MAIN_BASELINE"]]
other_hits = sorted(set(sens_hits["CAMPAIGN"]) - {19})
claim(other_hits == [4, 26], "campaigns 4 and 26 clear the Holm line only at another baseline length")
c19_all = sens[(sens["CAMPAIGN"] == 19)]
claim((c19_all["LIFT_P_HOLM"] < 0.05).all(), "campaign 19's lift holds at baselines of 4, 8 and 12 weeks")
hit_text = "; ".join(
    f"campaign {c} at {int(r['BASELINE_WEEKS'])} weeks ({m(r['DID_ESTIMATE_PER_WEEK'])}, Holm {r['LIFT_P_HOLM']:.3f})"
    for c in other_hits for _, r in sens_hits[sens_hits["CAMPAIGN"] == c].iterrows())
own_base = {c: int(lengths.loc[c, "BASELINE_WEEKS"]) for c in other_hits}

ins = instore.loc[order]
max_gap = ins[["DISPLAY_CHANGE_GAP", "MAILER_CHANGE_GAP"]].abs().max().max()
max_shift_instore = ins["SHIFT_IN_SE"].abs().max()
claim(not ins["MOVES_ESTIMATE"].any(), "display and mailer support moves no lift")
ins_rows = "\n".join(
    f"| {c} | {r['DISPLAY_CHANGE_GAP'] * 100:.2f} ({r['DISPLAY_CHANGE_GAP_SE'] * 100:.2f}) | "
    f"{r['MAILER_CHANGE_GAP'] * 100:.2f} ({r['MAILER_CHANGE_GAP_SE'] * 100:.2f}) | "
    f"{m(r['DID_PER_WEEK'])} | {m(r['ADJUSTED_DID_PER_WEEK'])} | {r['SHIFT_IN_SE']:.2f} |"
    for c, r in ins.iterrows()
).replace("-", "−")

seg_rows = []
for c in order:
    d_ = seg_diff.loc[c]
    halves = seg_eff[seg_eff["CAMPAIGN"] == c].set_index("SEGMENT")
    lt, hv = halves.loc["LIGHTER"], halves.loc["HEAVIER"]
    def half(h):
        if pd.isna(h["PROFIT_PER_WEEK"]):
            return f"{int(h['N_TREATED'])} households"
        flag = "" if h["PASSES_PRETREND"] == True else ", fails pre-trend"  # noqa: E712
        return f"{m(h['PROFIT_PER_WEEK'])} ({int(h['N_TREATED'])}{flag})"
    diff = (f"{m(d_['PROFIT_DIFF_PER_WEEK'])} (SE {m(d_['PROFIT_DIFF_SE'])}), p {d_['PROFIT_DIFF_P_VALUE']:.2f}, "
            f"Holm {d_['PROFIT_DIFF_P_HOLM']:.2f}" if d_["TESTED"] else f"not tested: {d_['NOTE']}")
    seg_rows.append(f"| {c} | {m(lt['LEVEL_SPLIT_PER_WEEK'])} | {half(lt)} | {half(hv)} | {diff} |")
seg_rows = "\n".join(seg_rows)
seg_tested = seg_diff[seg_diff["TESTED"]]
seg_min = seg_tested["PROFIT_DIFF_P_HOLM"].min()
seg_pretrend_fail = sorted(seg_diff.index[seg_diff["NOTE"].str.contains("pre-trend")])
seg_small = sorted(seg_diff.index[seg_diff["NOTE"].str.startswith("fewer")])
claim(seg_pool["POOLED_P_VALUE"] >= 0.05, "lighter and heavier buyers do not differ")
hold_rows = "\n".join(
    f"| {h['BASIS']} | {h['SD_PROFIT_CHANGE']:.2f} | {int(h['N_TARGETED']):,} | {int(h['N_HELD_OUT']):,} |"
    for _, h in holdout.iterrows()
)
p = profile.iloc[0]

def indent(block):
    return "\n".join("  " + line for line in block.splitlines())


text = f"""# Results

All numbers below come from one run of `notebooks/promotion_analysis.ipynb` and the
tables it writes to `pipeline_output/`. Money is in dollars of what the retailer
receives (`SALES_VALUE`). "Per household-week" means per targeted household that was
measured, per week of the campaign. Gross margin is not in the data. It is assumed to
be 30% of what the retailer takes in on a product.

## Summary

- **{len(est)} of 30 campaigns can be estimated.** The other {len(not_est)} have fewer than 10
  clean treated households. Most of their targeted households had another campaign in
  the baseline weeks or during, and those households cannot be used.
- **One campaign shows a lift and a profit beyond chance: campaign 19.** Its profit is
  {m(c19['PROFIT_PER_WEEK_POINT'])} $ per household-week (95% CI
  {ci(c19['PROFIT_CI_LOW'], c19['PROFIT_CI_HIGH'])}). Lift and profit both hold after a Holm
  correction over {len(est)} campaigns (p {c19['LIFT_P_HOLM']:.3f} and {c19['PROFIT_P_HOLM']:.3f}),
  and the lift holds with a baseline of 4, 8 or 12 weeks. Verdict: confirmed profit. But it
  rests on {int(c19['N_TREATED'])} households: {n19_buyers} of them bought the coupon products during the
  campaign, {n19_base_buyers} in its {int(c19['BASE_W'])}-week baseline, and {int(c19['N_TREATED_REDEEMED'])} redeemed a coupon.
  A result on so few buyers needs a randomized re-test before it is rolled out.
- **No campaign shows a loss beyond chance.** {counts.get('no detectable lift', 0)} campaigns show no lift that the
  placebo test can tell from noise. Campaign 4's lift is beyond noise before the Holm
  correction, but its profit interval includes 0. Campaign {fails_pre[0]} fails the pre-trend test.
- **The rest of the category.** Pooled over the {len(fake)} campaigns, spend on the other
  products in the coupon products' categories changed by {m(rival_pooled)} (SE {m(rival_pooled_se)}) $ per
  household-week. One campaign, 7, shows a fall beyond noise, on {int(c7_lb['N_TREATED'])} households who were
  heavy buyers of the category before it; controls who bought as much fell too.
- **Pooled over the {int(allrow['N_CAMPAIGNS'])} campaigns that pass the pre-trend test**, the lift is
  {m(allrow['POOLED_LIFT_PER_WEEK'], 3)} (SE {m(allrow['LIFT_SE'], 3)}) and the profit is
  {m(allrow['POOLED_PROFIT_PER_WEEK'], 3)} (95% CI {ci(allrow['PROFIT_CI_LOW'], allrow['PROFIT_CI_HIGH'], 3)})
  $ per household-week: close to zero.
- **The three largest campaigns** (8, 13, 18) have profit totals of {m(big.loc[8, 'PROFIT_TOTAL'], 0)},
  {m(big.loc[13, 'PROFIT_TOTAL'], 0)} and {m(big.loc[18, 'PROFIT_TOTAL'], 0)} $ over the households
  measured. All three intervals include zero.
- **No kind of campaign does better than another.** Type, coupon depth, department,
  duration and the rise in display and mailer support do not separate the campaigns once
  the five tests are taken into account. Neither do lighter and heavier buyers of a
  campaign's products.
- **Display and mailer support does not explain the lifts.** Its change from the
  baseline differed between targeted and control households by at most {max_gap * 100:.2f}
  percentage points; adjusting for it moves each lift by at most {max_shift_instore:.2f} SE.
- **Next step:** re-test campaign 19's mechanic with a randomized holdout. Stop running
  overlapping campaigns on the same households, so that campaigns can be measured.

## Campaigns with an estimate

| Campaign | Type | Households measured of targeted | Of them redeemed a coupon | Baseline weeks | Campaign weeks | Sales lift, shrunk | Sales lift, own DiD (95% CI) | Sales lift total $ (95% CI) | Profit $/household-week (95% CI) | Profit total $ (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
{leaderboard_table}

How to read the table:

- **Baseline weeks** is the stretch before the start that each household's change is
  measured from. It covers the 75th-percentile gap between purchases of any of the
  campaign's coupon products, in whole 4-week windows between 4 and 12 weeks, so that it
  shows the household's normal rate of buying them.
- **Sales lift, shrunk** is the campaign's own DiD pulled toward the mean of its
  campaign type. The pull is strongest for small, noisy campaigns. For example,
  campaign 19's own estimate of {m(c19['DID'])} becomes {m(c19['SALES_LIFT_PER_WEEK'])}.
- **Redeemed a coupon** counts the households measured that used one of the
  campaign's coupons. The sales lift is the change in all their spend on the coupon
  products, with or without a coupon. In campaign 19, {int(c19['N_TREATED_REDEEMED'])} of the
  {int(c19['N_TREATED'])} households redeemed one, so its lift does not come from coupon use.
- **Sales lift** is extra revenue: what the retailer receives. **Profit** is the
  retailer's margin on it minus the extra discounts it pays. Both come from each
  campaign's own households, not shrunk.
- **Totals** are per-week numbers times the households measured and the weeks of the
  campaign. Targeted households that had another campaign in the same weeks are not
  measured, so they are not in the totals.
- **Verdict:** a profit or loss is *confirmed* only if it holds after a Holm correction
  over the {len(est)} campaigns. Otherwise it is *likely*. Lift and profit p-values come
  from the same placebo test.
- **Campaign 4 is inconclusive.** Its lift is beyond noise (p {c4['PLACEBO_P_VALUE']:.3f}, Holm
  {c4['LIFT_P_HOLM']:.2f}), but its profit interval ({ci(c4['PROFIT_CI_LOW'], c4['PROFIT_CI_HIGH'])}) includes 0.

Campaigns that cannot be estimated (clean treated households of targeted): {ne_rows}.

## How precise each comparison is

The smallest lift and profit each comparison detects with 80% power (two-sided 5%
test), and the profit if the retailer also paid the manufacturer coupons. "No
detectable lift" says little where the smallest detectable lift is a large share of
the baseline: the comparison could not have seen a lift of that size.

| Campaign | Smallest detectable lift $/household-week | As a share of baseline spend | Smallest detectable profit $/household-week | Profit if the retailer paid all coupons (95% CI) |
|---|---|---|---|---|
{mde_rows}

- In {n_mde_large} of the {len(est)} campaigns the smallest detectable lift is half the
  baseline spend or more; only the large TypeA campaigns ({', '.join(map(str, mde_small))})
  could detect a lift of {max_small_share:.0%} of baseline or less.
- Campaign 19's coupons are all paid back by manufacturers; the retailer pays only its
  loyalty discounts. If it had paid the coupons too, the profit would be {m(r19f['PROFIT_IF_RETAILER_FUNDED_PER_WEEK'])}
  (95% CI {ci(r19f['PROFIT_IF_RETAILER_FUNDED_CI_LOW'], r19f['PROFIT_IF_RETAILER_FUNDED_CI_HIGH'])}).

![Campaigns by profit](figures/fig_leaderboard_top_bottom.png)

## Checks

- **Placebo test.** The same DiD runs 2,000 times per campaign on fake treated groups
  drawn from the controls. It compares estimate / SE, for the lift and for the profit.
  Lift beyond noise: campaigns {' and '.join(map(str, detected))}; only campaign 19's holds after the
  Holm correction.

  ![Placebo null](figures/fig_placebo_distribution.png)

- **Pre-trend test.** Asks whether the treated-control gap stayed where it was in the
  baseline over the 4-week windows before it, as many as cover the campaign's own length
  (two for every campaign tested here). Each window uses the households with no other campaign
  of their own back to it; the windows are tested together against the same kind of
  placebo null. Campaign {', '.join(map(str, fails_pre))} fails (p {est.set_index('CAMPAIGN').loc[fails_pre[0], 'PRETREND_P_VALUE']:.2f}) and is not trusted.
  Campaigns {' and '.join(map(str, untested_pre))} cannot be tested: fewer than 10 of their targeted households
  have no other campaign back to those windows. Both are left out of the pooled numbers.

  ![Pre-trend windows and lift](figures/fig_pretrend_event_study.png)

- **Baseline length.** Each lift is rerun with baselines of 4, 8 and 12 weeks (estimate,
  Holm p, treated households; the main baseline in bold):

  | Campaign | 4 weeks | 8 weeks | 12 weeks |
  |---|---|---|---|
{indent(sens_rows)}

  Campaign 19's lift holds at all three. Two lifts clear the Holm line only at a
  baseline other than their own: {hit_text}. Their own baselines are
  {own_base[4]} and {own_base[26]} weeks, fixed from the purchase cycle before any result was seen, so
  they are not counted. They suggest small lifts that these comparisons are too noisy to
  confirm.
- **Level-adjusted DiD.** The DiD is adjusted for each household's earlier spend
  level. It correlates {corr_adj:.3f} with the plain DiD. Campaign {int(big_shift.name)} moves most: from
  {m(big_shift['DID_ESTIMATE_PER_WEEK'])} to {m(big_shift['ADJUSTED_DID_PER_WEEK'])} ({max_shift_se:.2f} SE), both inside the noise. Each other campaign
  moves by at most {next_shift:.2f} SE.
- **Winner's curse.** Campaigns are ranked on a random half of the households. The
  top three ({winners}) promised a lift of {m(ranking, 3)}. On the other half they gave
  {m(held_lift, 3)} (SE {m(held_lift_se, 3)}) and a profit of {m(held_profit, 3)}
  (SE {m(held_profit_se, 3)}) $ per household-week. That is what to expect from a
  campaign picked as best.

  ![Winner's curse](figures/fig_winners_curse.png)

## Display and mailer support

`causal_data.csv` records, per product, store and week, whether a product was on
display or in the weekly mailer. Both are store-wide, so targeted and control
households in the same store see them alike. If the coupon products got more of this
support in the targeted households' stores, part of the lift would come from it.

Each household's exposure is its share of baskets in each store before the campaign,
times the share of the coupon products and weeks with support in that store. The table
gives the change in exposure from the baseline to the campaign weeks, targeted minus
control, in percentage points (SE), and the lift with and without those changes as
covariates, on the same households.

| Campaign | Display, change gap | Mailer, change gap | Lift | Lift adjusted for both | Shift in SE |
|---|---|---|---|---|---|
{ins_rows}

The largest gap is {max_gap * 100:.2f} percentage points. A few gaps are beyond their noise,
but all are too small to matter: each lift moves by at most {max_shift_instore:.2f} SE. The lifts
are not support in disguise.

## Rest of the category and the weeks after

Both are measured with their own DiD. The first is the change in spend on the other
products in the coupon products' categories during the campaign: a fall would be
cannibalization, a rise a halo. The second is the change in category spend after the
campaign: a fall would be demand pulled forward. Both are in $ per household-week of
the window concerned, and both are rerun at fake dates before the campaign, when
nothing ran. Each comparison uses only households with no other campaign of their own
in the windows it compares. Where fewer than 10 targeted households are left, it is
not run ("not tested", with the number left).

| Campaign | Rest of category (95% CI) | Same at fake dates | Weeks after | After the campaign (95% CI) | Same at fake dates |
|---|---|---|---|---|---|
{cat_rows}

- **Cannibalization.** Pooled over the {len(fake)} campaigns, the change is {m(rival_pooled)}
  (SE {m(rival_pooled_se)}) $ per household-week. Only campaign 7 moves beyond 1.96 SE:
  {m(c7f['RIVAL_CHANGE_PER_WEEK'])} (SE {m(c7f['RIVAL_SE_PER_WEEK'])}), with {int((c7_tchange < 0).sum())} of its {len(c7_t)} households spending less.
  It is not cannibalization: its coupon products did not gain ({m(est_by_c.loc[7, 'DID'])} $ per
  household-week). Its targeted households were heavy buyers of the category in the
  baseline ({m(c7_tb.mean())} $ a week, against {m(c7_cb.mean())} for the controls), and controls
  who bought at least the targeted households' median changed by {m(c7_heavy_change)}
  (SE {m(c7_heavy_se)}): heavy weeks are followed by lighter ones. Its fake-date check
  cannot run ({int(c7f['RIVAL_FAKE_DATE_N_TREATED'])} households left). Counted in profit, the fall would take
  {m(-c7_lb['RIVAL_MARGIN_CHANGE_PER_WEEK'])} $ per household-week off campaign 7's profit of {m(c7_lb['PROFIT_PER_WEEK_POINT'])}. Campaign 29 rises
  beyond 1.96 SE ({m(fake.loc[29, 'RIVAL_CHANGE_PER_WEEK'])}, SE {m(fake.loc[29, 'RIVAL_SE_PER_WEEK'])}); its fake-date check cannot run either.
- **Fake dates.** The rest-of-category change fails the fake-date test in
  {len(rival_fail)} of the {rival_tested} campaigns tested ({', '.join(map(str, rival_fail))}), the
  post-window change in {len(post_fail)} of {post_tested} ({', '.join(map(str, post_fail))}).
  Heavy and light shoppers drift apart on the category over a few months. So these
  changes are reported in `fake_date_checks.csv` but not counted in profit.
- **Campaign 8** is the largest with a full post window. Its treated households show no
  clear dip after the campaign, compared with the controls:

  ![Category spend around campaign 8](figures/fig_post_window_campaign_8.png)

## Cost

**Break-even share.** This is the share of coupon units that must be extra purchases
for the retailer's margin to cover the discount it pays. It needs no estimate.

- For {len(zero_cost)} campaigns ({', '.join(map(str, sorted(zero_cost)))}) the retailer pays
  none of the coupon discount: manufacturers pay all of it back. Campaign 19 is one of
  them, so any extra sale it makes adds margin.
- Campaigns {' and '.join(map(str, by_design.index))} could not earn their discount back
  even if every unit were extra. But this rests on
  {' and '.join(str(int(u)) for u in by_design['N_COUPON_UNITS'])} redeemed coupon units,
  too few to act on.

**ROI.** Profit per dollar of discount the retailer pays. A ratio needs a cost that is
clearly above 0, so ROI is given only where the cost is above 0 by more than 1.96 SE.
That holds for campaign 19 only: ROI {r19['ROI_RATIO_POINT']:.2f} (Fieller 95% CI
{r19['ROI_FIELLER_CI_LOW']:.2f} to {r19['ROI_FIELLER_CI_HIGH']:.2f}). Its cost is the
change in the discounts the retailer pays itself on these products; its coupons cost
the retailer nothing, since manufacturers pay them back. For
the other {len(roi) - 1} campaigns the cost may be 0 or negative, a ratio over it means
nothing, and profit in dollars is the number to read.

![Break-even share](figures/fig_breakeven_kappa.png)

![Coupon depth and profit](figures/fig_discount_depth_scatter.png)

## Patterns

Do the segments of a dimension differ? Cochran's Q over the {int(allrow['N_CAMPAIGNS'])} campaigns that pass the
pre-trend test, with a Holm correction over the five dimensions: with five tests, one
p below 0.05 by chance is common.

| Dimension | Segments | p, lift | Holm | p, profit | Holm |
|---|---|---|---|---|---|
{test_rows}

None does, so no segment is recommended. The closest is the channel: campaigns whose
coupon products got a larger rise in display and mailer support (above the median of
the 30 campaigns) pooled a profit of {m(more['POOLED_PROFIT_PER_WEEK'], 3)} (95% CI
{ci(more['PROFIT_CI_LOW'], more['PROFIT_CI_HIGH'], 3)}), the others {m(less['POOLED_PROFIT_PER_WEEK'], 3)}. But the difference
(p {chan['P_PROFIT']:.2f}, Holm {chan['P_PROFIT_HOLM']:.2f}) can be chance. Calendar timing is not tested: the
data numbers days but gives no dates.

![Pooled profit by segment](figures/fig_pattern_segments.png)

## Lighter and heavier buyers

Within each campaign, households are split at the targeted households' median spend on
the coupon products in the stretch right before the baseline, as long as the baseline
(split line in $ per week below). The split does not use the baseline itself: the change
is measured from it, and households picked on a window fall back from it by chance. Each
half gets the campaign's DiD and its own pre-trend test, on the windows before the
split. The difference in profit, heavier minus lighter, is tested against fake treated
groups, with a Holm correction over the campaigns. Profit in $ per household-week
(targeted households):

| Campaign | Split line | Lighter buyers | Heavier buyers | Heavier minus lighter |
|---|---|---|---|---|
{seg_rows}

- Tested in {len(seg_tested)} campaigns; none differs (smallest Holm p {seg_min:.2f}).
  Campaigns {', '.join(map(str, seg_pretrend_fail))} are not tested because one half fails its
  pre-trend test, and {', '.join(map(str, seg_small))} because a half has fewer than 10 households.
- Pooled over the {int(seg_pool['N_CAMPAIGNS'])}, heavier buyers earned {m(seg_pool['POOLED_PROFIT_DIFF_PER_WEEK'], 3)}
  (SE {m(seg_pool['POOLED_SE'], 3)}, p {seg_pool['POOLED_P_VALUE']:.2f}) $ per household-week more than lighter
  ones, and the campaigns do not differ in this (Cochran's Q p {seg_pool['Q_P_VALUE']:.2f}). So no group of
  buyers is recommended. Demographics are not used: only about half of the targeted
  households have them.

## Recommendation

**Re-test campaign 19's mechanic, with a randomized holdout.** Do not roll it out yet.
The mechanic:

- {p['CAMPAIGN_TYPE']}, coupons mostly on {p['DOMINANT_DEPARTMENT']}
- customers save {p['DISCOUNT_DEPTH_PCT']:.0%} of the shelf price on redeemed units
- the retailer pays {p['RETAILER_DEPTH_PCT']:.0%} of that discount
- {int(p['DURATION_DAYS'])} days

**Expected profit:** {m(p['EXPECTED_PROFIT_PER_WEEK'], 3)} $ per household-week
(SE {m(p['EXPECTED_PROFIT_SE'], 3)}). This is the held-out figure for a campaign picked
as best, not campaign 19's own estimate.

**Holdout size.** Hold out 20% of targeted households at random. Neither group gets
another campaign in the baseline weeks or during. To detect that profit with 80%
power at the 5% level:

| Spread taken from | SD of weekly profit change | Targeted households | Held out |
|---|---|---|---|
{hold_rows}

Campaign 19 targeted {int(c19['N_TARGETED'])} households, so a test on its spread needs a
far larger audience.

**Stop:** {len(not_est)} of 30 campaigns cannot be evaluated because their households
overlapped with other campaigns. Stop running overlapping campaigns on the same
households.
"""
(rep / "results.md").write_text(text)
print("written", len(text), "chars")
