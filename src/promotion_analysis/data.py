"""Reference tables, coupon de-duplication, repurchase cycles, and baseline and post-window lengths."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .config import Config

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Repurchase cycle per commodity, outside the household's own campaigns
# --------------------------------------------------------------------------- #
#
# The post window after a campaign must be at least as long as the products'
# normal repurchase cycle, or purchases pulled forward would fall outside it.
# The cycle is measured on the gaps between a household's purchases that no
# campaign of its own overlaps. Campaigns it was not assigned to do not count:
# their coupons did not reach it. So no campaign-free period is needed, which a
# retailer with campaigns running all year would not have.
def _own_campaign_windows(campaign_desc, campaign_table):
    """{household: array of [START_DAY, END_DAY] of the campaigns it was assigned to}."""
    windows = campaign_desc.set_index("CAMPAIGN")[["START_DAY", "END_DAY"]]
    return {
        hh: windows.loc[sorted(set(camps))].to_numpy()
        for hh, camps in campaign_table.groupby("HOUSEHOLD_KEY")["CAMPAIGN"]
    }


def _median_gaps_outside_own_campaigns(days, group_col, own_windows, min_purchases):
    """
    days: one row per (household_key, group_col, DAY) on which the household bought
    from the group. A gap between two consecutive such days counts if no campaign
    the household was assigned to overlaps it, its two days included. Returns,
    per (group, household) with at least min_purchases - 1 counted gaps, the
    household's median gap in days (column "median"), and a boolean array of which
    gaps were counted.
    """
    days = days.drop_duplicates().sort_values(["household_key", group_col, "DAY"])
    days["PREV_DAY"] = days.groupby(["household_key", group_col])["DAY"].shift()
    gaps = days.dropna(subset=["PREV_DAY"]).reset_index(drop=True)

    counted = np.ones(len(gaps), dtype=bool)
    for hh, idx in gaps.groupby("household_key").indices.items():
        own = own_windows.get(hh)
        if own is None:
            continue
        first, last = gaps["PREV_DAY"].to_numpy()[idx], gaps["DAY"].to_numpy()[idx]
        overlaps = (own[:, 0][None, :] <= last[:, None]) & (first[:, None] <= own[:, 1][None, :])
        counted[idx] = ~overlaps.any(axis=1)
    gaps = gaps[counted]

    per_household = (gaps.assign(GAP=gaps["DAY"] - gaps["PREV_DAY"])
                     .groupby([group_col, "household_key"])["GAP"].agg(["median", "size"]))
    return per_household[per_household["size"] >= min_purchases - 1], counted


def _summarise_cycles(per_household, group_col):
    """n_households and the median, 75th and 90th percentile of the households' median gaps."""
    return (
        per_household.groupby(group_col)["median"]
        .agg(n_households="count", median_gap="median",
             p75_gap=lambda s: np.percentile(s, 75),
             p90_gap=lambda s: np.percentile(s, 90))
        .reset_index()
        .sort_values("n_households", ascending=False)
    )


def estimate_repurchase_cycles(cfg, campaign_desc, campaign_table, product, min_purchases=3):
    """
    Streams transaction_data.csv once and collects, per household and commodity,
    the days the household bought it. A gap between two consecutive purchase
    days counts if no campaign the household was assigned to (campaign_table)
    overlaps it, its two days included. A household with at least
    min_purchases - 1 such gaps for a commodity contributes its median gap.

    Returns one row per commodity: n_households and the median, 75th and 90th
    percentile (median_gap, p75_gap, p90_gap) of those households' median gaps,
    in days.
    """
    log.info("Estimating repurchase cycles outside each household's own campaigns")
    product_commodity = product.set_index("PRODUCT_ID")["COMMODITY_DESC"]

    parts = []
    for chunk in pd.read_csv(cfg.paths["transaction"], chunksize=cfg.transaction_chunksize):
        chunk.columns = [c.strip() for c in chunk.columns]
        chunk = chunk[chunk["QUANTITY"] > 0]
        chunk = chunk.assign(COMMODITY_DESC=chunk["PRODUCT_ID"].map(product_commodity)).dropna(
            subset=["COMMODITY_DESC"])
        parts.append(chunk[["household_key", "COMMODITY_DESC", "DAY"]].drop_duplicates())

    per_household, counted = _median_gaps_outside_own_campaigns(
        pd.concat(parts, ignore_index=True), "COMMODITY_DESC",
        _own_campaign_windows(campaign_desc, campaign_table), min_purchases)
    log.info(f"Gaps between purchases outside the household's own campaigns: {counted.sum():,} of "
             f"{len(counted):,} ({counted.mean():.1%})")
    if per_household.empty:
        log.warning("No household has enough gaps outside its own campaigns for any commodity; "
                    "post windows fall back to their default length.")
        return pd.DataFrame(columns=["COMMODITY_DESC", "n_households", "median_gap", "p75_gap", "p90_gap"])

    summary = _summarise_cycles(per_household, "COMMODITY_DESC")
    log.info(f"Repurchase-cycle estimates computed for {len(summary)} commodities "
             f"(households with >= {min_purchases - 1} gaps outside their own campaigns)")
    return summary


def estimate_basket_cycles(cfg, campaign_desc, campaign_table, coupon, min_purchases=3):
    """
    The repurchase cycle of each campaign's basket: as estimate_repurchase_cycles,
    with a purchase day being a day the household bought any of the campaign's
    coupon products. This is how often a household buys the products whose
    spend the campaign's DiD compares, so it sets how long a baseline must be to
    measure that spend's normal rate (build_campaign_baseline_windows).

    Returns one row per campaign: CAMPAIGN, n_households, median_gap, p75_gap,
    p90_gap (days).
    """
    log.info("Estimating the repurchase cycle of each campaign's coupon products")
    eligible = dedupe_coupon_table(coupon)[["CAMPAIGN", "PRODUCT_ID"]].drop_duplicates()
    campaigns_of_product = eligible.groupby("PRODUCT_ID")["CAMPAIGN"].apply(list)

    parts = []
    for chunk in pd.read_csv(cfg.paths["transaction"], chunksize=cfg.transaction_chunksize):
        chunk.columns = [c.strip() for c in chunk.columns]
        chunk = chunk[(chunk["QUANTITY"] > 0) & chunk["PRODUCT_ID"].isin(campaigns_of_product.index)]
        chunk = chunk[["household_key", "PRODUCT_ID", "DAY"]].drop_duplicates()
        chunk = chunk.assign(CAMPAIGN=chunk["PRODUCT_ID"].map(campaigns_of_product)).explode("CAMPAIGN")
        parts.append(chunk[["household_key", "CAMPAIGN", "DAY"]].drop_duplicates())

    per_household, _ = _median_gaps_outside_own_campaigns(
        pd.concat(parts, ignore_index=True), "CAMPAIGN",
        _own_campaign_windows(campaign_desc, campaign_table), min_purchases)
    if per_household.empty:
        return pd.DataFrame(columns=["CAMPAIGN", "n_households", "median_gap", "p75_gap", "p90_gap"])
    summary = _summarise_cycles(per_household, "CAMPAIGN").sort_values("CAMPAIGN").reset_index(drop=True)
    summary["CAMPAIGN"] = summary["CAMPAIGN"].astype(int)
    return summary


# Commodity labels in product.csv that name no group of similar products: a
# placeholder, unknown or corporate entries, and coupon entries. They are not
# categories, so they get no repurchase cycle and no category spend.
NON_CATEGORY_COMMODITIES = {
    "", "NO COMMODITY DESCRIPTION", "UNKNOWN", "(CORP USE ONLY)", "MISCELLANEOUS(CORP USE ONLY)",
    "COUPON", "COUPON/MISC ITEMS", "COUPONS/STORE & MFG",
}


def load_reference_tables(cfg: Config) -> dict:
    """
    Load the six small reference CSVs, plus the last day of the transaction file
    ("last_data_day"). Campaign windows are cut at that day: a window that runs
    past the data would otherwise be scaled as if all its days were observed.
    COMMODITY_DESC is set to NaN for NON_CATEGORY_COMMODITIES.
    """
    log.info("Loading reference tables")

    campaign_desc = pd.read_csv(cfg.paths["campaign_desc"])
    campaign_table = pd.read_csv(cfg.paths["campaign_table"])
    coupon = pd.read_csv(cfg.paths["coupon"])
    coupon_redempt = pd.read_csv(cfg.paths["coupon_redempt"])
    product = pd.read_csv(cfg.paths["product"])
    hh_demographic = pd.read_csv(cfg.paths["hh_demographic"])

    # Normalize column names defensively (source files have been observed to
    # vary in case/whitespace across this dataset family).
    for df in (campaign_desc, campaign_table, coupon, coupon_redempt, product, hh_demographic):
        df.columns = [c.strip().upper() for c in df.columns]
    product["COMMODITY_DESC"] = product["COMMODITY_DESC"].mask(
        product["COMMODITY_DESC"].str.strip().isin(NON_CATEGORY_COMMODITIES))

    last_data_day = int(pd.read_csv(cfg.paths["transaction"], usecols=["DAY"])["DAY"].max())
    runs_past_data = campaign_desc["END_DAY"] > last_data_day
    if runs_past_data.any():
        log.warning(f"Campaign(s) {campaign_desc.loc[runs_past_data, 'CAMPAIGN'].tolist()} end after the "
                    f"last day of data ({last_data_day}); their windows are measured up to that day.")
    campaign_desc["END_DAY"] = campaign_desc["END_DAY"].clip(upper=last_data_day)

    return {
        "campaign_desc": campaign_desc,
        "campaign_table": campaign_table,
        "coupon": coupon,
        "coupon_redempt": coupon_redempt,
        "product": product,
        "hh_demographic": hh_demographic,
        "last_data_day": last_data_day,
    }


# --------------------------------------------------------------------------- #
# Coupon de-duplication; post-window and baseline lengths per campaign
# --------------------------------------------------------------------------- #

def dedupe_coupon_table(coupon: pd.DataFrame) -> pd.DataFrame:
    """
    coupon.csv is an eligibility table with 5,164 exact-duplicate rows (4.15%)
    across (CAMPAIGN, COUPON_UPC, PRODUCT_ID) triplets. Drop exact duplicates
    only -- do NOT collapse legitimate one-coupon-to-many-product mappings.
    """
    before = len(coupon)
    coupon_dedup = coupon.drop_duplicates(
        subset=["CAMPAIGN", "COUPON_UPC", "PRODUCT_ID"]
    ).copy()
    dropped = before - len(coupon_dedup)
    log.info(f"coupon.csv: dropped {dropped} exact-duplicate rows ({dropped/before:.2%})")
    return coupon_dedup


def build_campaign_post_windows(repurchase_cycles, coupon, product,
                                default_weeks=4, min_weeks=2, cap_weeks=16, min_households=30):
    """
    Post-window length in weeks per campaign: the longest p75 repurchase gap
    (estimate_repurchase_cycles) among the commodities of its coupon products,
    rounded up to whole weeks. Only commodities whose gap rests on at least
    min_households households count: a percentile of a handful of households
    is noise, and the longest one would set the window. A household that stocked up on any of them during
    the campaign has then usually had time to run out and buy again, so a dip
    from purchases pulled forward falls inside the window. default_weeks if no
    commodity of the campaign has a known gap; at least min_weeks, at most
    cap_weeks.
    Returns ({CAMPAIGN: weeks}, breakdown table).
    """
    product_commodity = product.set_index("PRODUCT_ID")["COMMODITY_DESC"]
    elig = coupon[["CAMPAIGN", "PRODUCT_ID"]].drop_duplicates()
    elig["COMMODITY_DESC"] = elig["PRODUCT_ID"].map(product_commodity)
    enough = repurchase_cycles["n_households"] >= min_households
    gap_lookup = repurchase_cycles[enough].set_index("COMMODITY_DESC")["p75_gap"]

    breakdown = []
    for campaign, group in elig.groupby("CAMPAIGN"):
        gaps = gap_lookup.reindex(sorted(set(group["COMMODITY_DESC"].dropna()))).dropna()
        weeks = int(np.ceil(gaps.max() / 7)) if not gaps.empty else default_weeks
        breakdown.append({
            "CAMPAIGN": campaign,
            "LONGEST_CYCLE_COMMODITY": gaps.idxmax() if not gaps.empty else None,
            "P75_GAP_DAYS": gaps.max() if not gaps.empty else np.nan,
            "POST_WEEKS": min(max(weeks, min_weeks), cap_weeks),
        })

    breakdown_df = pd.DataFrame(breakdown).sort_values("CAMPAIGN")
    capped = breakdown_df.loc[breakdown_df["P75_GAP_DAYS"] > 7 * cap_weeks, "CAMPAIGN"].tolist()
    if capped:
        log.warning(f"Post window cut to cap_weeks={cap_weeks} for campaign(s) {capped}: "
                    f"some of their products are bought again later than that.")
    log.info(f"Post-window range: {breakdown_df['POST_WEEKS'].min()}-{breakdown_df['POST_WEEKS'].max()} weeks")
    return breakdown_df.set_index("CAMPAIGN")["POST_WEEKS"].to_dict(), breakdown_df


def build_campaign_baseline_windows(basket_cycles, campaign_ids, window_weeks=Config.pre_window_weeks,
                                    max_weeks=Config.max_baseline_weeks, min_households=30):
    """
    Baseline length in weeks per campaign: the p75 repurchase gap of its coupon
    products as a basket (estimate_basket_cycles), rounded up to whole windows of
    window_weeks, at least one window and at most max_weeks.

    The baseline is the spend each household's change is measured from, so it
    has to show the household's normal rate of buying these products. One
    shorter than the gap between purchases mostly records whether a purchase
    happened to fall inside it, and if households were picked for the campaign
    because they had bought little lately, a short baseline catches that dip and
    the return to normal shows up as a lift. A basket bought every week is
    measured in one window; a rarely bought one needs several. The basket's
    gap, not its slowest commodity's (as for the post window), is what counts
    here: a slow commodity carries little of a frequently bought basket's spend.

    A longer baseline needs a longer span free of the household's other
    campaigns, so it is not longer than the products need. A campaign without a
    gap resting on min_households households gets one window.
    Returns ({CAMPAIGN: weeks}, breakdown table).
    """
    cycles = basket_cycles.set_index("CAMPAIGN")
    breakdown = []
    for campaign in sorted(campaign_ids):
        known = campaign in cycles.index and cycles.loc[campaign, "n_households"] >= min_households
        p75 = cycles.loc[campaign, "p75_gap"] if known else np.nan
        windows = int(np.ceil(p75 / (7 * window_weeks))) if known else 1
        weeks = int(min(max(windows, 1) * window_weeks, max_weeks // window_weeks * window_weeks))
        breakdown.append({"CAMPAIGN": campaign, "BASKET_P75_GAP_DAYS": p75, "BASELINE_WEEKS": weeks})
    breakdown_df = pd.DataFrame(breakdown)
    log.info("Baseline length (weeks) -> campaigns: "
             + ", ".join(f"{w}: {len(g)}" for w, g in breakdown_df.groupby("BASELINE_WEEKS")))
    return breakdown_df.set_index("CAMPAIGN")["BASELINE_WEEKS"].to_dict(), breakdown_df
