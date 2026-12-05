"""The display and mailer check on households whose exposure is known."""
import numpy as np
import pandas as pd

from promotion_analysis.instore import day_to_week, run_instore_check

START, END = 300, 341  # a 6-week campaign; its 4-week baseline is days 272-299


def households(seed=0, n_treated=400, n_control=1600, display_effect=4.0):
    """Store A puts 5 of the campaign's 10 coupon products on display in every
    campaign week, store B none; 80% of the treated and 20% of the controls shop in
    store A. Spend on the coupon products rises with the display, and the coupons
    themselves do nothing."""
    rng = np.random.default_rng(seed)
    hh = np.arange(n_treated + n_control)
    treated = hh < n_treated
    store_a = rng.random(hh.size) < np.where(treated, 0.8, 0.2)
    baseline = rng.normal(30, 10, hh.size)
    during = baseline + 6 * display_effect * 0.5 * store_a + rng.normal(0, 10, hh.size)
    outcomes = pd.DataFrame({"HOUSEHOLD_KEY": hh, "CAMPAIGN": 1, "BASELINE_WEEKS": 4,
                             "Y_ELIGIBLE_SALES": during, "Y_BASELINE_ELIGIBLE_SALES": baseline})
    episodes = pd.DataFrame({"HOUSEHOLD_KEY": hh[treated], "CAMPAIGN": 1,
                             "START_DAY": START, "END_DAY": END, "DURATION_DAYS": END - START + 1})
    baskets = pd.DataFrame({"household_key": np.repeat(hh, 3), "DAY": np.tile([200, 250, 280], hh.size),
                            "STORE_ID": np.repeat(np.where(store_a, 1, 2), 3)})
    weeks = range(day_to_week(START - 28), day_to_week(END) + 1)
    support = pd.DataFrame([
        {"CAMPAIGN": 1, "STORE_ID": 1, "WEEK_NO": w, "DISPLAY": 5 if w >= day_to_week(START) else 0,
         "MAILER": 0, "ANY": 5 if w >= day_to_week(START) else 0} for w in weeks
    ] + [{"CAMPAIGN": 1, "STORE_ID": 2, "WEEK_NO": w, "DISPLAY": 0, "MAILER": 2, "ANY": 2}
         for w in weeks if w < day_to_week(START)])
    return episodes, outcomes, support, pd.Series({1: 10}), baskets


def test_weeks_follow_the_data_files():
    assert [day_to_week(d) for d in (1, 5, 6, 12, 13, 711)] == [1, 1, 2, 2, 3, 102]


def test_a_display_seen_more_by_the_treated_is_found_and_adjusted_for():
    row = run_instore_check(*households()).iloc[0]
    assert abs(row["DISPLAY_CHANGE_GAP"] - 0.5 * 0.6) < 3 * row["DISPLAY_CHANGE_GAP_SE"]
    assert row["DID_PER_WEEK"] > 0.8  # 4 x 0.5 x (0.8 - 0.2) = 1.2 from the display alone
    assert abs(row["ADJUSTED_DID_PER_WEEK"]) < 3 * row["ADJUSTED_SE"]
    assert row["MOVES_ESTIMATE"]


def test_no_display_gap_leaves_the_estimate_alone():
    row = run_instore_check(*households(display_effect=0.0)).iloc[0]
    assert abs(row["SHIFT_IN_SE"]) < 0.5
    assert not row["MOVES_ESTIMATE"]


def test_weeks_the_file_does_not_cover_are_not_read_as_no_support():
    episodes, outcomes, support, n_products, baskets = households()
    late = support[support["WEEK_NO"] < day_to_week(START)]  # the file ends before the campaign
    row = run_instore_check(episodes, outcomes, late, n_products, baskets).iloc[0]
    assert row["N_TREATED"] == 0
    assert pd.isna(row["SHIFT_IN_SE"])


def test_without_the_file_the_check_is_skipped(tmp_path):
    from promotion_analysis.config import Config
    from promotion_analysis.instore import load_instore_support
    assert load_instore_support(Config(tmp_path), pd.DataFrame(columns=["CAMPAIGN", "PRODUCT_ID"])) == (None, None)
