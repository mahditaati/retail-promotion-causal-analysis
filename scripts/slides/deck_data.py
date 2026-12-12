"""Collect the numbers the slides show into one JSON file, from pipeline_output/.

build_deck.js reads that file, so every number on a slide comes from the run.
Usually called by build.sh, not directly.

usage: python scripts/slides/deck_data.py [--repo PATH] [--out FILE]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from promotion_analysis.did import comparison_rows, comparison_setup

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2],
                    help="repository root (default: the one this script is in)")
parser.add_argument("--out", type=Path, default=None,
                    help="where to write the JSON (default: pipeline_output/deck_data.json)")
args = parser.parse_args()
out = args.repo / "pipeline_output"
json_path = args.out or out / "deck_data.json"
lb = pd.read_csv(out / "master_campaign_leaderboard.csv")
pooled = pd.read_csv(out / "pooled_campaign_effects.csv").set_index("CAMPAIGN")
econ = pd.read_csv(out / "campaign_margin_economics.csv").set_index("CAMPAIGN")
fake = pd.read_csv(out / "fake_date_checks.csv").set_index("CAMPAIGN")
ps = pd.read_csv(out / "post_selection_held_out.csv")
tests = pd.read_csv(out / "campaign_pattern_tests.csv")
summ = pd.read_csv(out / "campaign_pattern_discovery.csv")
hold = pd.read_csv(out / "holdout_design.csv")
prof = pd.read_csv(out / "recommended_next_campaign_profile.csv").iloc[0]
lengths = pd.read_csv(out / "campaign_window_lengths.csv").set_index("CAMPAIGN")
sens = pd.read_csv(out / "baseline_sensitivity.csv")
instore = pd.read_csv(out / "display_mailer_check.csv")
seg_pool = pd.read_csv(out / "segment_pooled_difference.csv").iloc[0]
seg_diff = pd.read_csv(out / "segment_differences.csv")
uo = pd.read_csv(out / "universal_outcomes.csv")
episodes = pd.read_csv(out / "episode_table_with_outcomes.csv")
est = lb[lb.IS_DIRECT_ESTIMATE == 1]
ne = lb[lb.IS_DIRECT_ESTIMATE == 0].sort_values("N_TARGETED", ascending=False)
SHORT = {"CONFIRMED PROFIT": "Confirmed profit", "CONFIRMED LOSS": "Confirmed loss",
         "LIKELY PROFIT -- not significant after Holm correction": "Likely profit",
         "LIKELY LOSS -- not significant after Holm correction": "Likely loss",
         "INCONCLUSIVE -- CI too wide": "Inconclusive",
         "NO DETECTABLE LIFT -- inside placebo null": "No detectable lift",
         "UNRELIABLE -- fails pre-trend test": "Fails pre-trend test",
         "NOT ESTIMABLE -- fewer than 10 clean treated or control households": "Not estimable"}
f = lambda x: None if pd.isna(x) else float(x)
rows = [dict(c=int(r.CAMPAIGN), type=econ.loc[r.CAMPAIGN, "DESCRIPTION"], n=int(r.N_TREATED), tgt=int(r.N_TARGETED),
             weeks=f(r.CAMPAIGN_WEEKS), lift=f(r.SALES_LIFT_PER_WEEK), did=f(pooled.loc[r.CAMPAIGN, "DID_ESTIMATE_PER_WEEK"]),
             p=f(r.PROFIT_PER_WEEK_POINT), lo=f(r.PROFIT_CI_LOW), hi=f(r.PROFIT_CI_HIGH),
             tot=f(r.PROFIT_TOTAL), tlo=f(r.PROFIT_TOTAL_CI_LOW), thi=f(r.PROFIT_TOTAL_CI_HIGH),
             v=SHORT[r.VERDICT], plift=f(r.PLACEBO_P_VALUE), hl=f(r.LIFT_P_HOLM), hp=f(r.PROFIT_P_HOLM),
             base=int(lengths.loc[r.CAMPAIGN, "BASELINE_WEEKS"]), redeemed=int(r.N_TREATED_REDEEMED),
             lift_detected=bool(r.LIFT_DETECTED == True), pretrend=None if pd.isna(r.PASSES_PRETREND) else bool(r.PASSES_PRETREND))  # noqa: E712
        for r in est.itertuples()]
d = pooled[pooled.IS_DIRECT_ESTIMATE == 1]
windows, linked, never = comparison_setup(episodes, uo)
c19_rows, _ = comparison_rows(19, windows, episodes, uo, linked, never)
c19_sens = sens[sens.CAMPAIGN == 19]
chan = tests.set_index("DIMENSION").loc["IN_STORE_SUPPORT_BIN"]
seg = lambda prefix: summ[(summ.DIMENSION == "IN_STORE_SUPPORT_BIN") & summ.SEGMENT_VALUE.str.startswith(prefix)].iloc[0]
allrow = summ[summ.DIMENSION == "ALL"].iloc[0]
data = dict(
    rows=rows,
    not_est=[dict(c=int(r.CAMPAIGN), n=int(r.N_TREATED), tgt=int(r.N_TARGETED), type=econ.loc[r.CAMPAIGN, "DESCRIPTION"]) for r in ne.itertuples()],
    verdicts={SHORT[k]: int(v) for k, v in lb.VERDICT.value_counts().items()},
    pooled=dict(lift=f(allrow.POOLED_LIFT_PER_WEEK), lift_se=f(allrow.LIFT_SE), p=f(allrow.POOLED_PROFIT_PER_WEEK),
                lo=f(allrow.PROFIT_CI_LOW), hi=f(allrow.PROFIT_CI_HIGH), n=int(allrow.N_CAMPAIGNS)),
    corr_adj=float(np.corrcoef(d.DID_ESTIMATE_PER_WEEK, d.ADJUSTED_DID_PER_WEEK)[0, 1]),
    ws=dict(winners=[int(c) for c in ps.CAMPAIGN], ranking=f(ps.RANKING_ESTIMATE_PER_WEEK_A.mean()),
            held=f(ps.HELD_OUT_ESTIMATE_PER_WEEK.mean()), held_se=f(np.sqrt((ps.HELD_OUT_SE_PER_WEEK**2).sum())/len(ps)),
            profit=f(ps.HELD_OUT_PROFIT_PER_WEEK.mean()), profit_se=f(np.sqrt((ps.HELD_OUT_PROFIT_SE_PER_WEEK**2).sum())/len(ps))),
    fake=dict(rival_fail=[int(c) for c in fake.index[fake.RIVAL_PASSES_FAKE_DATE == False]],  # noqa: E712, NaN = not tested
              post_fail=[int(c) for c in fake.index[fake.POST_PASSES_FAKE_DATE == False]], n=len(fake),  # noqa: E712
              rival_tested=int(fake.RIVAL_PASSES_FAKE_DATE.notna().sum()), post_tested=int(fake.POST_PASSES_FAKE_DATE.notna().sum()),
              post_measured=int(fake.POST_CATEGORY_CHANGE_PER_POST_WEEK.notna().sum()),
              post_beyond=int((fake.POST_CATEGORY_CHANGE_PER_POST_WEEK.abs() > 1.96 * fake.POST_SE_PER_POST_WEEK).sum()),
              post={int(c): dict(real=f(fake.loc[c, "POST_CATEGORY_CHANGE_PER_POST_WEEK"]), fake=f(fake.loc[c, "POST_FAKE_DATE_CHANGE_PER_POST_WEEK"])) for c in [8, 13, 18]}),
    zero_cost=sorted(int(c) for c in econ.index[econ.RETAILER_DEPTH_PCT == 0]),
    by_design=[dict(c=int(c), units=int(econ.loc[c, "N_COUPON_UNITS"]), k=f(econ.loc[c, "BREAK_EVEN_KAPPA_STAR"])) for c in econ.index[econ.UNPROFITABLE_BY_DESIGN]],
    tests=[dict(dim=t.DIMENSION, pl=f(t.P_LIFT), pp=f(t.P_PROFIT), plh=f(t.P_LIFT_HOLM), pph=f(t.P_PROFIT_HOLM)) for t in tests.itertuples()],
    channel=dict(more=f(seg("RAISED MORE").POOLED_PROFIT_PER_WEEK), less=f(seg("RAISED LESS").POOLED_PROFIT_PER_WEEK),
                 p=f(chan.P_PROFIT), holm=f(chan.P_PROFIT_HOLM)),
    buyers=dict(n=int(seg_pool.N_CAMPAIGNS), diff=f(seg_pool.POOLED_PROFIT_DIFF_PER_WEEK), se=f(seg_pool.POOLED_SE), p=f(seg_pool.POOLED_P_VALUE),
                min_holm=f(seg_diff.PROFIT_DIFF_P_HOLM.min())),
    instore=dict(max_gap_pp=f(instore[["DISPLAY_CHANGE_GAP", "MAILER_CHANGE_GAP"]].abs().max().max() * 100), max_shift=f(instore.SHIFT_IN_SE.abs().max())),
    c19=dict(buyers=int((c19_rows.Y_ELIGIBLE_SALES > 0).sum()), holds_all_baselines=bool((c19_sens.LIFT_P_HOLM < 0.05).all())),
    baseline_counts={int(w): int(n) for w, n in lengths.BASELINE_WEEKS.value_counts().sort_index().items()},
    hold=[dict(basis=h.BASIS, sd=f(h.SD_PROFIT_CHANGE), n=int(h.N_TARGETED), held=int(h.N_HELD_OUT)) for h in hold.itertuples()],
    profile=dict(type=prof.CAMPAIGN_TYPE, dept=prof.DOMINANT_DEPARTMENT, depth=f(prof.DISCOUNT_DEPTH_PCT),
                 rdepth=f(prof.RETAILER_DEPTH_PCT), days=int(prof.DURATION_DAYS), exp=f(prof.EXPECTED_PROFIT_PER_WEEK), exp_se=f(prof.EXPECTED_PROFIT_SE)),
)
json_path.write_text(json.dumps(data, indent=1))
print(f"wrote {json_path}")
