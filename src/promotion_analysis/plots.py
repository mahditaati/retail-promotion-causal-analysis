"""Figures written to pipeline_output/."""
from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, PercentFormatter
import numpy as np
import pandas as pd

from .data import dedupe_coupon_table
from .did import _comparison_rows


# --------------------------------------------------------------------------- #
# Charts of the cross-campaign patterns
# --------------------------------------------------------------------------- #
#
# Three charts, drawn from what is already computed (pattern_summary,
# pattern_tests, campaign_level_patterns, master_leaderboard), no new estimation:
#
#   1. Segment charts (one per dimension): pooled profit per segment with its
#      95% interval, and in the title whether the segments differ at all
#      (pattern_tests), so a segment that looks good by chance is not read as a
#      finding.
#   2. Discount-depth scatter: every campaign's coupon depth vs its profit per
#      household-week, colored by VERDICT.
#   3. Leaderboard chart: campaigns by profit with their bootstrap CIs as error
#      bars, so the ranking is shown with its uncertainty.

VERDICT_COLORS = {
    "CONFIRMED PROFIT": "#2ca02c",
    "LIKELY PROFIT -- not significant after Holm correction": "#98df8a",
    "CONFIRMED LOSS": "#d62728",
    "LIKELY LOSS -- not significant after Holm correction": "#ff9896",
    "INCONCLUSIVE -- CI too wide": "#7f7f7f",
    "NO DETECTABLE LIFT -- inside placebo null": "#9467bd",
    "UNRELIABLE -- fails pre-trend test": "#bcbd22",
    "FALSE POSITIVE -- winner's curse (fails on held-out half)": "#ff7f0e",
    "NOT ESTIMABLE -- fewer than 10 clean treated or control households": "#c7c7c7",
}


def plot_segment_bars(pattern_summary, pattern_tests, save_dir="pipeline_output"):
    tests = pattern_tests.set_index("DIMENSION")
    dimensions = list(tests.index)
    fig, axes = plt.subplots(1, len(dimensions), figsize=(5 * len(dimensions), 4.5), sharex=True)
    axes = np.atleast_1d(axes)
    for ax, dim in zip(axes, dimensions):
        seg = pattern_summary[pattern_summary["DIMENSION"] == dim].sort_values("POOLED_PROFIT_PER_WEEK")
        labels = [f"{value} (n={n})" for value, n in zip(seg["SEGMENT_VALUE"], seg["N_CAMPAIGNS"])]
        ax.barh(labels, seg["POOLED_PROFIT_PER_WEEK"], xerr=1.96 * seg["PROFIT_SE"], color="#9ecae1", capsize=3)
        ax.axvline(0, color="black", linewidth=0.8)
        ax.set_title(f"{dim}\nsegments differ: p = {tests.loc[dim, 'P_PROFIT']:.2f}", fontsize=10)
        ax.set_xlabel("Pooled profit ($ per household-week, 95% CI)")
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_pattern_segments.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig


def plot_discount_depth_scatter(campaign_level_patterns, save_dir="pipeline_output"):
    fig, ax = plt.subplots(figsize=(9, 6))
    df = campaign_level_patterns.dropna(subset=["DISCOUNT_DEPTH_PCT", "PROFIT_PER_WEEK_POINT"])

    for verdict, color in VERDICT_COLORS.items():
        sub = df[df["VERDICT"] == verdict]
        if sub.empty:
            continue
        ax.scatter(
            sub["DISCOUNT_DEPTH_PCT"], sub["PROFIT_PER_WEEK_POINT"],
            label=verdict, color=color, s=70, edgecolor="black", linewidth=0.4, alpha=0.85,
        )

    ax.axhline(0, color="black", linewidth=0.8)
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_xlabel("Coupon depth (share of shelf price saved on redeemed units)")
    ax.set_ylabel("Profit ($ per household-week)")
    ax.set_title("Discount depth vs. profit, by campaign verdict")
    ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_discount_depth_scatter.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig


def plot_leaderboard(master_leaderboard, top_n=10, save_dir="pipeline_output"):
    df = master_leaderboard.dropna(subset=["PROFIT_PER_WEEK_POINT"]).copy()
    top = df.nlargest(top_n, "PROFIT_PER_WEEK_POINT")
    bottom = df.nsmallest(top_n, "PROFIT_PER_WEEK_POINT")
    combined = pd.concat([bottom, top]).drop_duplicates("CAMPAIGN").sort_values("PROFIT_PER_WEEK_POINT")

    err_low = (combined["PROFIT_PER_WEEK_POINT"] - combined["PROFIT_CI_LOW"]).clip(lower=0)
    err_high = (combined["PROFIT_CI_HIGH"] - combined["PROFIT_PER_WEEK_POINT"]).clip(lower=0)

    colors = [VERDICT_COLORS.get(v, "#c7c7c7") for v in combined["VERDICT"]]

    fig, ax = plt.subplots(figsize=(9, max(5, 0.35 * len(combined))))
    ax.barh(
        combined["CAMPAIGN"].astype(str), combined["PROFIT_PER_WEEK_POINT"],
        xerr=[err_low, err_high], color=colors, capsize=3,
    )
    ax.axvline(0, color="black", linewidth=0.8)
    shown = [v for v in VERDICT_COLORS if v in set(combined["VERDICT"])]
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=VERDICT_COLORS[v]) for v in shown],
              labels=shown, fontsize=8, loc="lower right")
    ax.set_xlabel("Profit ($ per household-week, bootstrap 95% CI)")
    shown_all = len(combined) == len(df)
    ax.set_title("Campaigns by profit" if shown_all else f"Best {top_n} and worst {top_n} campaigns by profit")
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_leaderboard_top_bottom.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig


# ---- Placebo null: where zero sits for this estimator ----------------------
def plot_placebo_distribution(placebo_draws, pooled_results, n_campaigns=3, save_dir="pipeline_output"):
    """
    One panel for each of the n_campaigns tested campaigns with the most treated
    households: the placebo null of the sales lift (the same estimator run on
    fake treatment groups, divided by its SE), its median, i.e. where zero
    actually sits for this estimator, and the campaign's own estimate / SE.
    """
    lift_draws = placebo_draws[placebo_draws["TEST"] == "lift"]
    tested = pooled_results[pooled_results["PLACEBO_P_VALUE"].notna()].nlargest(n_campaigns, "N_TREATED")

    fig, axes = plt.subplots(1, len(tested), figsize=(5 * len(tested), 4), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, (_, row) in zip(axes, tested.iterrows()):
        null = lift_draws.loc[lift_draws["CAMPAIGN"] == row["CAMPAIGN"], "PLACEBO_T"]
        ax.hist(null, bins=30, color="#c7c7c7", edgecolor="white", label="fake treatments")
        ax.axvline(null.median(), color="black", linewidth=1, linestyle="--", label="placebo median")
        ax.axvline(row["DID_ESTIMATE_PER_WEEK"] / row["SE_PER_WEEK"], color="#d62728", linewidth=2.5,
                   label="estimate")
        ax.set_title(f"Campaign {row['CAMPAIGN']}: n={int(row['N_TREATED'])}, p={row['PLACEBO_P_VALUE']:.2f}")
        ax.set_xlabel("Sales lift / its standard error")
    axes[0].set_ylabel("Placebo draws")
    axes[0].legend(fontsize=8)
    fig.suptitle("Placebo null vs. estimate")
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_placebo_distribution.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig


# ---- Pre-trend: the treated-control gap before and during each campaign ----
def plot_pretrend_event_study(pretrend_by_window, pooled_results, campaign_desc, baseline_weeks_by_campaign,
                              save_dir="pipeline_output"):
    """
    One panel per campaign with a direct estimate: how far the treated-control
    gap in spend on its coupon products moved from the baseline, in $ per
    household-week with 95% intervals. Before the baseline it is the pre-trend
    test's DiD of each window (run_pretrend_test; it should sit at 0); during
    the campaign it is the sales lift (DID_ESTIMATE_PER_WEEK). The baseline is
    the reference, 0 by construction.
    """
    tested = pooled_results[pooled_results["IS_DIRECT_ESTIMATE"] == 1].sort_values("N_TREATED", ascending=False)
    ends = campaign_desc.set_index("CAMPAIGN")
    n_cols = 4
    n_rows = int(np.ceil(len(tested) / n_cols))
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(4 * n_cols, 3 * n_rows), squeeze=False)
    for ax, (_, row) in zip(axes.flat, tested.iterrows()):
        campaign = row["CAMPAIGN"]
        weeks = (ends.loc[campaign, "END_DAY"] - ends.loc[campaign, "START_DAY"] + 1) / 7
        baseline = baseline_weeks_by_campaign[campaign]
        pre = pretrend_by_window[pretrend_by_window["CAMPAIGN"] == campaign]
        mid = (pre["WINDOW_START_WEEK"] + pre["WINDOW_END_WEEK"]) / 2
        ax.errorbar(mid, pre["GAP_CHANGE_PER_WEEK"], yerr=1.96 * pre["SE_PER_WEEK"], fmt="o", color="#1f77b4",
                    capsize=3, label="window before the baseline")
        ax.errorbar([weeks / 2], [row["DID_ESTIMATE_PER_WEEK"]], yerr=[1.96 * row["SE_PER_WEEK"]], fmt="s",
                    color="#d62728", capsize=3, label="campaign (sales lift)")
        ax.axvspan(-baseline, 0, color="#c7c7c7", alpha=0.4, label="baseline")
        ax.axvspan(0, weeks, color="#ffdd57", alpha=0.3, label="campaign window")
        ax.axhline(0, color="black", linewidth=0.8)
        p = row.get("PRETREND_P_VALUE", np.nan)
        test = f"pre-trend p={p:.2f}" if pd.notna(p) else "pre-trend not tested"
        ax.set_title(f"Campaign {campaign} (n={int(row['N_TREATED'])}), {test}", fontsize=9)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    for ax in axes.flat[len(tested):]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("Gap change ($ per HH-week)")
    for ax in axes[-1, :]:
        ax.set_xlabel("Weeks relative to campaign start")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="lower right", fontsize=9)
    fig.suptitle("Treated-control gap in coupon-product spend, relative to the baseline")
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_pretrend_event_study.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig


# ---- Winner's curse: ranking estimate vs held-out estimate -----------------
def plot_winners_curse_shrinkage(post_selection_summary, save_dir="pipeline_output"):
    """
    Uses post_selection_summary (run_post_selection_pipeline):
    RANKING_ESTIMATE_PER_WEEK_A (shrunk half-A estimate that selected each
    winner) vs HELD_OUT_ESTIMATE_PER_WEEK (its own half-B DiD, +/- 1.96 SE).
    """
    df = post_selection_summary.sort_values("RANKING_ESTIMATE_PER_WEEK_A", ascending=False)
    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(df))
    ax.plot(x, df["RANKING_ESTIMATE_PER_WEEK_A"], "o-", color="#d62728",
            label="ranking estimate, half A (what selected it)")
    ax.errorbar(x, df["HELD_OUT_ESTIMATE_PER_WEEK"], yerr=1.96 * df["HELD_OUT_SE_PER_WEEK"],
                fmt="o", color="#2ca02c", capsize=3, label="held-out estimate, half B (95% CI)")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([f"Campaign {c}" for c in df["CAMPAIGN"]])
    ax.set_ylabel("Sales lift per household-week ($)")
    ax.set_title("Winner's curse: half-A ranking estimate vs. held-out half-B estimate")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_winners_curse.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig


# ---- Break-even kappa*: incremental share needed to cover the discount -----
def plot_breakeven_kappa(margin_econ, save_dir="pipeline_output"):
    """
    Uses margin_econ (BREAK_EVEN_KAPPA_STAR: the retailer's share of the coupon
    discount over the margin on the shelf price left after the loyalty
    discount). It needs no counterfactual: a bar above 1.0 means the discount
    cannot be earned back even if every coupon unit were an extra purchase.
    """
    df = margin_econ.dropna(subset=["BREAK_EVEN_KAPPA_STAR"]).sort_values("BREAK_EVEN_KAPPA_STAR")
    colors = ["#d62728" if v >= 1.0 else "#2ca02c" for v in df["BREAK_EVEN_KAPPA_STAR"]]

    fig, ax = plt.subplots(figsize=(9, max(5, 0.3 * len(df))))
    ax.barh(df["CAMPAIGN"].astype(str), df["BREAK_EVEN_KAPPA_STAR"], color=colors)
    ax.axvline(1.0, color="black", linewidth=1.2, linestyle="--",
               label="break-even (100% of units would need to be incremental)")
    ax.set_xlabel("kappa* = retailer-paid coupon discount % / (margin on shelf price - loyalty discount %)")
    ax.set_title("Break-even share of extra units per campaign\n(from coupon depth and margin, before any estimate)")
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_breakeven_kappa.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig


# ---- Post window: category spend after the campaign ------------------------
def plot_post_campaign_window(episodes, universal_outcomes, cfg, tables, campaign_id, post_days,
                              pre_weeks=4, save_dir="pipeline_output"):
    """
    Weekly spend on the campaign's category (its coupon products and every
    product in their commodities, as in build_universal_outcomes) per household, for its treated households and its controls
    (_comparison_rows, with no other campaign of their own up to the end of the
    post window, as in the post-window DiD) that are in the panel to its end,
    from pre_weeks before the start to the end of the post window (post_days).
    Only full weeks are drawn. Pull-forward would show as the
    treated line falling towards the controls after the campaign. The groups
    differ in level; the DiD compares changes, so read the gap, not the levels.
    """
    linked_campaigns_by_hh = episodes.groupby("HOUSEHOLD_KEY")["CAMPAIGN"].apply(set).to_dict()
    never_linked_hh = set(universal_outcomes["HOUSEHOLD_KEY"].unique()) - set(linked_campaigns_by_hh)
    windows = episodes.drop_duplicates("CAMPAIGN").set_index("CAMPAIGN")[["START_DAY", "END_DAY", "DURATION_DAYS"]]
    treated_rows, control_rows = _comparison_rows(
        campaign_id, windows, episodes, universal_outcomes, linked_campaigns_by_hh, never_linked_hh,
        days_after_end=post_days,
    )
    groups = {name: set(rows.dropna(subset=["Y_POST_CATEGORY_SALES"])["HOUSEHOLD_KEY"])
              for name, rows in (("treated", treated_rows), ("control", control_rows))}

    start, end = (int(d) for d in windows.loc[campaign_id, ["START_DAY", "END_DAY"]])
    window_start, window_end = start - pre_weeks * 7, end + post_days
    product_commodity = tables["product"].set_index("PRODUCT_ID")["COMMODITY_DESC"]
    coupon = dedupe_coupon_table(tables["coupon"])
    eligible = set(coupon.loc[coupon["CAMPAIGN"] == campaign_id, "PRODUCT_ID"])
    commodities = set(pd.Series(list(eligible)).map(product_commodity).dropna())

    totals = {name: pd.Series(dtype=float) for name in groups}
    for chunk in pd.read_csv(cfg.paths["transaction"], chunksize=cfg.transaction_chunksize):
        chunk.columns = [c.strip() for c in chunk.columns]
        sub = chunk[chunk["DAY"].between(window_start, window_end) & (chunk["QUANTITY"] > 0)]
        sub = sub[sub["PRODUCT_ID"].isin(eligible) | sub["PRODUCT_ID"].map(product_commodity).isin(commodities)]
        rel_week = (sub["DAY"] - start) // 7
        for name, households in groups.items():
            in_group = sub["household_key"].isin(households)
            weekly = sub.loc[in_group, "SALES_VALUE"].groupby(rel_week[in_group]).sum()
            totals[name] = totals[name].add(weekly, fill_value=0.0)

    weeks = [w for w in range(-pre_weeks, (window_end - start) // 7 + 1) if start + 7 * w + 6 <= window_end]
    fig, ax = plt.subplots(figsize=(9, 5))
    for name, color in (("treated", "#d62728"), ("control", "#1f77b4")):
        per_household = [totals[name].get(w, 0.0) / len(groups[name]) for w in weeks]
        ax.plot(weeks, per_household, "o-", color=color, label=f"{name} (n={len(groups[name])})")
    ax.axvspan(-0.5, (end - start + 1) / 7 - 0.5, color="#ffdd57", alpha=0.3, label="campaign window")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlabel("Weeks relative to campaign start")
    ax.set_ylabel("Category spend per household ($ per week)")
    ax.set_title(f"Campaign {campaign_id}: category spend before, during and after the campaign")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{save_dir}/fig_post_window_campaign_{campaign_id}.png", dpi=150, bbox_inches="tight")
    plt.show()
    return fig
