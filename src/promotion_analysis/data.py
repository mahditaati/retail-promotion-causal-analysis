"""Reference tables, coupon de-duplication, repurchase cycles and post-window lengths."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .config import Config

log = logging.getLogger("campaign_pipeline")


# --------------------------------------------------------------------------- #
# Repurchase cycle per commodity, from unpromoted days
# --------------------------------------------------------------------------- #
#
# The post window after a campaign must be at least as long as the products'
# normal repurchase cycle, or purchases pulled forward would fall outside it.
# The cycle is measured on unpromoted days only: any day inside ANY campaign's
# window is left out (not just the household's own campaigns), since a
# household can be exposed to promotional pricing or marketing even from
# campaigns it is not linked to.
def estimate_repurchase_cycles(cfg, campaign_desc, product, min_purchases=3):
    """
    Streams transaction_data.csv once. For each household x commodity pair,
    computes inter-purchase day gaps using ONLY unpromoted days -- i.e. days
    outside every campaign's [START_DAY, END_DAY] window.

    Uses the whole transaction history. Days outside [day_min, day_max], the
    span from the first campaign start to the last campaign end, are
    unpromoted by definition; days inside it go through a per-day check. In
    this data the campaigns cover every day of that span (224 to the last day
    of data), so the cycles come from the days before the first campaign.
    """
    log.info("Estimating repurchase cycles from unpromoted transaction days")

    windows = campaign_desc[["START_DAY", "END_DAY"]].to_numpy()
    day_min, day_max = int(campaign_desc["START_DAY"].min()), int(campaign_desc["END_DAY"].max())

    def _is_promoted_day(day):
        return np.any((windows[:, 0] <= day) & (day <= windows[:, 1]))

    all_days = np.arange(day_min, day_max + 1)
    promoted_lookup = pd.Series(
        [_is_promoted_day(d) for d in all_days], index=all_days
    )

    product_commodity = product.set_index("PRODUCT_ID")["COMMODITY_DESC"]
    purchase_days = {}
    total_rows_seen = 0
    total_unpromoted_rows = 0

    for chunk in pd.read_csv(cfg.paths["transaction"], chunksize=cfg.transaction_chunksize):
        chunk.columns = [c.strip() for c in chunk.columns]
        total_rows_seen += len(chunk)
        chunk["COMMODITY_DESC"] = chunk["PRODUCT_ID"].map(product_commodity)
        chunk = chunk.dropna(subset=["COMMODITY_DESC"])

        # Days inside the campaign season: check the lookup.
        # Days outside it: unpromoted by definition, keep automatically.
        inside_season = chunk["DAY"].between(day_min, day_max)
        is_promoted = pd.Series(False, index=chunk.index)
        if inside_season.any():
            is_promoted.loc[inside_season] = promoted_lookup.reindex(
                chunk.loc[inside_season, "DAY"]
            ).to_numpy()

        chunk = chunk[~is_promoted]
        total_unpromoted_rows += len(chunk)
        if chunk.empty:
            continue

        grp = chunk.groupby(["household_key", "COMMODITY_DESC"])["DAY"].apply(
            lambda s: sorted(s.unique())
        )
        for (hh, commodity), days in grp.items():
            key = (hh, commodity)
            purchase_days.setdefault(key, [])
            purchase_days[key].extend(days)

    log.info(f"Unpromoted rows kept: {total_unpromoted_rows} / {total_rows_seen} "
              f"({total_unpromoted_rows/total_rows_seen:.1%})")

    rows = []
    for (hh, commodity), days in purchase_days.items():
        days = sorted(set(days))
        if len(days) < min_purchases:
            continue
        gaps = np.diff(days)
        rows.append({"COMMODITY_DESC": commodity, "HOUSEHOLD_KEY": hh, "MEDIAN_GAP_DAYS": np.median(gaps)})

    gap_df = pd.DataFrame(rows)
    if gap_df.empty:
        log.warning("No household-commodity pairs met min_purchases threshold on unpromoted "
                     "days -- returning empty summary. Check total_unpromoted_rows above.")
        return pd.DataFrame(columns=["COMMODITY_DESC", "n_households", "median_gap", "p75_gap", "p90_gap"])

    summary = (
        gap_df.groupby("COMMODITY_DESC")["MEDIAN_GAP_DAYS"]
        .agg(n_households="count", median_gap="median",
             p75_gap=lambda s: np.percentile(s, 75),
             p90_gap=lambda s: np.percentile(s, 90))
        .reset_index()
        .sort_values("n_households", ascending=False)
    )
    log.info(f"Repurchase-cycle estimates computed for {len(summary)} commodities "
             f"(households with >= {min_purchases} unpromoted purchases only)")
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
# Post-window length per campaign, from the repurchase cycle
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
                                default_weeks=4, min_weeks=2, cap_weeks=16):
    """
    Post-window length in weeks per campaign: the longest p75 repurchase gap
    (estimate_repurchase_cycles) among the commodities of its coupon products,
    rounded up to whole weeks. A household that stocked up on any of them during
    the campaign has then usually had time to run out and buy again, so a dip
    from purchases pulled forward falls inside the window. default_weeks if no
    commodity of the campaign has a known gap; at least min_weeks, at most
    cap_weeks.
    Returns ({CAMPAIGN: weeks}, breakdown table).
    """
    product_commodity = product.set_index("PRODUCT_ID")["COMMODITY_DESC"]
    elig = coupon[["CAMPAIGN", "PRODUCT_ID"]].drop_duplicates()
    elig["COMMODITY_DESC"] = elig["PRODUCT_ID"].map(product_commodity)
    gap_lookup = repurchase_cycles.set_index("COMMODITY_DESC")["p75_gap"]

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
