"""Next campaign, expected numbers, holdout size and stop list."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .bootstrap import profit_change
from .config import Config
from .economics import margin_on_shelf
from .leaderboard import CONFIRMED_LOSS, LIKELY_LOSS, PROFIT_VERDICTS, Z_POWER

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Recommendation, expected numbers, holdout design and stop list
# --------------------------------------------------------------------------- #
#
# Reads the results of the earlier steps; no new estimation except the spread used to
# size the holdout. The recommendation follows the evidence:
#   - A segment is recommended only if its dimension separates the segments
#     (pattern_tests, P_PROFIT_HOLM < 0.05: Holm over the dimensions) and its
#     pooled profit interval is above 0.
#   - Lighter or heavier buyers of the coupon products are named only if the
#     profit difference between them, pooled over the campaigns where it was
#     tested (segments.run_segment_effects), is significant at 5%.
#   - Otherwise the next campaign is a randomized test of the mechanic of the
#     campaign(s) with a lift and a profit interval above 0 (verdict confirmed
#     or likely profit), not a roll-out: with this many campaigns tested, one
#     profit interval above 0 can be chance, so each is shown with its
#     Holm-corrected p-values.
#   - Expected numbers come from the post-selection half B: households that
#     played no part in picking the best campaigns. A campaign's own estimate
#     overstates what picking it again delivers (winner's curse).
#   - The holdout is sized on the per-household weekly profit change of the
#     campaign to be tested, to detect the expected profit (80% power, 5%
#     two-sided, 20% of the targeted households held out at random).
# Stop list: confirmed and likely losses; campaigns that cannot be evaluated because too
# few of their targeted households are left to compare, mostly because the others
# had another campaign in the baseline weeks before or during (comparison_rows); and campaigns whose retailer-paid coupon discount cannot
# be earned back even if every coupon unit were an extra purchase
# (UNPROFITABLE_BY_DESIGN), when that depth rests on enough coupon units.

MIN_COUPON_UNITS = 30          # depth from fewer redeemed units is a handful of baskets


def holdout_households(sd_change, effect, holdout_share):
    """Targeted households needed so that a holdout of holdout_share detects `effect`."""
    return (Z_POWER * sd_change / effect) ** 2 * (1 / (1 - holdout_share) + 1 / holdout_share)


def generate_campaign_recommendations(
    pattern_summary, pattern_tests, campaign_level_patterns, post_selection_summary, margin_econ,
    household_arrays, duration_weeks_by_campaign, episodes, margin=0.30, holdout_share=0.20,
    segment_pooled=None,
):
    log.info("Generating next-campaign recommendation, holdout design and stop list...")
    cp = campaign_level_patterns.set_index("CAMPAIGN")
    tested = cp[cp["IS_DIRECT_ESTIMATE"] == 1].copy()
    promising = tested[tested["VERDICT"].isin(PROFIT_VERDICTS)]
    n_confirmed = int((promising["PROFIT_P_HOLM"] < 0.05).sum())

    # ---- 1. Headline
    print("=" * 78)
    print(f"{len(promising)} of {len(tested)} campaigns with their own estimate show a lift and a profit interval "
          f"above 0; {n_confirmed} of them stay significant after Holm correction over the {len(tested)} campaigns "
          f"tested ({len(cp)} in all, {len(cp) - len(tested)} not estimable).")
    print(f"By chance alone about {0.025 * len(tested):.1f} of {len(tested)} would show a profit interval above 0.")
    for campaign, row in promising.iterrows():
        print(f"- Campaign {campaign} ({row['CAMPAIGN_TYPE']}, {row['DOMINANT_DEPARTMENT']}, "
              f"{int(row['N_TREATED'])} clean treated households measured): profit {row['PROFIT_PER_WEEK_POINT']:.3f} $/household-week "
              f"(95% CI {row['PROFIT_CI_LOW']:.3f} to {row['PROFIT_CI_HIGH']:.3f}); lift p {row['PLACEBO_P_VALUE']:.3f} "
              f"(Holm {row['LIFT_P_HOLM']:.3f}), profit p {row['PROFIT_P_VALUE']:.3f} (Holm {row['PROFIT_P_HOLM']:.3f}).")
    print(f"Gross margin assumed {margin:.0%} of what the retailer takes in; it is not in the data.")

    # ---- 2. Patterns
    overall = pattern_summary[pattern_summary["DIMENSION"] == "ALL"].iloc[0]
    print("=" * 78)
    print(f"All {int(overall['N_CAMPAIGNS'])} campaigns used, pooled: lift {overall['POOLED_LIFT_PER_WEEK']:.3f} "
          f"(SE {overall['LIFT_SE']:.3f}), profit {overall['POOLED_PROFIT_PER_WEEK']:.3f} "
          f"(95% CI {overall['PROFIT_CI_LOW']:.3f} to {overall['PROFIT_CI_HIGH']:.3f}) $/household-week.")
    for _, test in pattern_tests.iterrows():
        print(f"- {test['DIMENSION']:<20} segments differ? lift p {test['P_LIFT']:.2f} (Holm {test['P_LIFT_HOLM']:.2f}), "
              f"profit p {test['P_PROFIT']:.2f} (Holm {test['P_PROFIT_HOLM']:.2f})")
    differing = set(pattern_tests.loc[pattern_tests["P_PROFIT_HOLM"] < 0.05, "DIMENSION"])
    supported = pattern_summary[pattern_summary["DIMENSION"].isin(differing) & (pattern_summary["PROFIT_CI_LOW"] > 0)]
    if supported.empty:
        print("No dimension separates its segments: no supported pattern. No segment is recommended.")
    buyer_group = None
    if segment_pooled is not None and segment_pooled["N_CAMPAIGNS"].iloc[0] > 0:
        row = segment_pooled.iloc[0]
        print(f"Heavier minus lighter buyers of the coupon products, over {int(row['N_CAMPAIGNS'])} campaigns: profit "
              f"{row['POOLED_PROFIT_DIFF_PER_WEEK']:.3f} $/household-week (SE {row['POOLED_SE']:.3f}, "
              f"p {row['POOLED_P_VALUE']:.2f}).")
        if row["POOLED_P_VALUE"] < 0.05:
            buyer_group = "heavier" if row["POOLED_PROFIT_DIFF_PER_WEEK"] > 0 else "lighter"
            print(f"Target the {buyer_group} buyers of the coupon products.")
        else:
            print("No difference between lighter and heavier buyers is supported: neither is recommended.")
    elif segment_pooled is not None:
        print("The difference between lighter and heavier buyers could not be tested in any campaign.")

    # ---- 3. Next campaign
    print("=" * 78)
    profile_cols = ["CAMPAIGN_TYPE", "DOMINANT_DEPARTMENT", "DISCOUNT_DEPTH_PCT", "RETAILER_DEPTH_PCT",
                    "DURATION_DAYS", "N_TREATED", "PROFIT_PER_WEEK_POINT", "PROFIT_CI_LOW", "PROFIT_CI_HIGH"]
    if not supported.empty:
        recommendation = "run the supported segment(s)"
        profile = supported.copy()
    elif not promising.empty:
        recommendation = "re-test the mechanic of the campaign(s) with a lift and a profit interval above 0, with a randomized holdout"
        profile = promising[profile_cols].reset_index()
    elif not post_selection_summary.empty:
        recommendation = "no campaign shows a lift and a profit; test the best held-out campaign with a randomized holdout"
        best = post_selection_summary.sort_values("HELD_OUT_PROFIT_PER_WEEK", ascending=False)["CAMPAIGN"].iloc[0]
        profile = cp.loc[[best], profile_cols].reset_index()
    else:
        recommendation = ("no campaign shows a lift and a profit, and none can be checked on held-out households; "
                          "no campaign to recommend")
        profile = pd.DataFrame(columns=["CAMPAIGN", *profile_cols])
    print(f"Next campaign: {recommendation}.")
    for _, row in profile.iterrows():
        if "DIMENSION" in row:
            print(f"- {row['DIMENSION']}: {row['SEGMENT_VALUE']} (pooled profit {row['POOLED_PROFIT_PER_WEEK']:.3f}, "
                  f"95% CI {row['PROFIT_CI_LOW']:.3f} to {row['PROFIT_CI_HIGH']:.3f})")
        else:
            print(f"- Like campaign {row['CAMPAIGN']}: {row['CAMPAIGN_TYPE']}, coupons mostly on {row['DOMINANT_DEPARTMENT']}, "
                  f"customer saves {row['DISCOUNT_DEPTH_PCT']:.0%} of shelf price on redeemed units, retailer pays "
                  f"{row['RETAILER_DEPTH_PCT']:.0%}, {int(row['DURATION_DAYS'])} days.")

    # ---- 4. Expected numbers (held-out half)
    n_top = len(post_selection_summary)
    if n_top == 0:
        print("No campaign has its own estimate on both halves of the households: no held-out expectation.")
    expected_lift = post_selection_summary["HELD_OUT_ESTIMATE_PER_WEEK"].mean()
    expected_lift_se = np.sqrt((post_selection_summary["HELD_OUT_SE_PER_WEEK"] ** 2).sum()) / max(n_top, 1)
    expected_profit = post_selection_summary["HELD_OUT_PROFIT_PER_WEEK"].mean()
    expected_profit_se = np.sqrt((post_selection_summary["HELD_OUT_PROFIT_SE_PER_WEEK"] ** 2).sum()) / max(n_top, 1)
    ranking_lift = post_selection_summary["RANKING_ESTIMATE_PER_WEEK_A"].mean()
    print(f"Expected: the {n_top} best campaigns picked on one half of the households, measured on the other half, "
          f"give lift {expected_lift:.3f} (SE {expected_lift_se:.3f}) and profit {expected_profit:.3f} "
          f"(SE {expected_profit_se:.3f}) $/household-week; the ranking promised lift {ranking_lift:.3f}.")
    for campaign, row in promising.iterrows():
        print(f"Campaign {campaign} is chosen for its own estimate ({row['PROFIT_PER_WEEK_POINT']:.3f}); a campaign chosen "
              f"for a high estimate tends to do less on a new run.")
        if campaign not in set(post_selection_summary["CAMPAIGN"]):
            print("It has too few targeted households to be measured on a held-out half, so the held-out figure "
                  "above is the best available expectation for it.")
    profile["EXPECTED_PROFIT_PER_WEEK"] = expected_profit
    profile["EXPECTED_PROFIT_SE"] = expected_profit_se

    # ---- 5. Holdout design
    share = margin_econ.set_index("CAMPAIGN")["RETAILER_PRICE_SHARE"]

    def _profit_change_sd(campaign):
        change = profit_change(household_arrays[campaign]["treated"], margin_on_shelf(margin, share[campaign]))
        return float(np.std(change / duration_weeks_by_campaign[campaign], ddof=1))

    sd = pd.Series({c: _profit_change_sd(c) for c in household_arrays}, name="SD")
    rows = [{"BASIS": f"campaign {c}", "SD_PROFIT_CHANGE": sd[c]} for c in profile.get("CAMPAIGN", pd.Series(dtype=int))]
    for campaign_type, values in sd.groupby(cp.loc[sd.index, "CAMPAIGN_TYPE"]):
        basis = f"{campaign_type} (1 campaign)" if len(values) == 1 else f"{campaign_type} (median of {len(values)})"
        rows.append({"BASIS": basis, "SD_PROFIT_CHANGE": values.median()})
    holdout = pd.DataFrame(rows)
    if not expected_profit > 0:
        print("The held-out profit of the best campaigns is not above 0: there is no expected gain to size a test for.")
        holdout = holdout.iloc[0:0]
    effect = expected_profit
    holdout["EFFECT_TO_DETECT"] = effect
    holdout["HOLDOUT_SHARE"] = holdout_share
    holdout["N_TARGETED"] = holdout_households(holdout["SD_PROFIT_CHANGE"], effect, holdout_share).round()
    holdout["N_HELD_OUT"] = (holdout["N_TARGETED"] * holdout_share).round()
    if not holdout.empty:
        print(f"Holdout: hold out {holdout_share:.0%} of targeted households at random; neither group gets another "
              f"campaign in its baseline weeks before it or during it. To detect {effect:.3f} $/household-week "
              f"of profit:")
    for _, row in holdout.iterrows():
        print(f"- {row['BASIS']:<28} sd {row['SD_PROFIT_CHANGE']:.2f}: {int(row['N_TARGETED']):,} targeted households")

    # ---- 6. Stop list
    targeted = episodes.groupby("CAMPAIGN").size()
    baseline_weeks = (episodes.groupby("CAMPAIGN")["BASELINE_WEEKS"].max() if "BASELINE_WEEKS" in episodes
                      else pd.Series(dtype=float))
    stop = [{"CAMPAIGN": c, "REASON": "confirmed loss" if cp.loc[c, "VERDICT"] == CONFIRMED_LOSS
             else "likely loss (not significant after Holm correction)"}
            for c in cp.index[cp["VERDICT"].isin([CONFIRMED_LOSS, LIKELY_LOSS])]]
    stop += [{"CAMPAIGN": c, "REASON": f"cannot be evaluated: {int(targeted[c])} targeted households, "
                                       f"{int(cp.loc[c, 'N_TREATED'])} without another campaign in the "
                                       f"{baseline_weeks.get(c, Config.pre_window_weeks):.0f}-week baseline or "
                                       f"during and in the panel from the baseline to the end"}
             for c in cp.index[cp["IS_DIRECT_ESTIMATE"] == 0]]
    by_design = margin_econ[margin_econ["UNPROFITABLE_BY_DESIGN"]]
    stop += [{"CAMPAIGN": r["CAMPAIGN"], "REASON": f"retailer-paid discount cannot be earned back "
                                                   f"(kappa* {r['BREAK_EVEN_KAPPA_STAR']:.2f})"}
             for _, r in by_design[by_design["N_COUPON_UNITS"] >= MIN_COUPON_UNITS].iterrows()]
    stop_list = pd.DataFrame(stop, columns=["CAMPAIGN", "REASON"])
    too_few = by_design[by_design["N_COUPON_UNITS"] < MIN_COUPON_UNITS]
    print("=" * 78)
    print(f"Stop: {int((stop_list['REASON'] == 'confirmed loss').sum())} confirmed and "
          f"{int(stop_list['REASON'].str.startswith('likely loss').sum())} likely losses; "
          f"{int((cp['IS_DIRECT_ESTIMATE'] == 0).sum())} of {len(cp)} campaigns cannot be evaluated because most of "
          f"their targeted households also had another campaign -- stop overlapping campaigns on the same households.")
    if not too_few.empty:
        print(f"Unprofitable by design but measured on fewer than {MIN_COUPON_UNITS} coupon units, not acted on "
              f"(campaign: coupon units): " + ", ".join(f"{r['CAMPAIGN']}: {int(r['N_COUPON_UNITS'])}" for _, r in too_few.iterrows()))

    return {"tested": tested, "recommended_profile": profile, "holdout_design": holdout, "stop_list": stop_list,
            "buyer_group": buyer_group}
