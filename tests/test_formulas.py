import math

import pandas as pd
import pytest

from promotion_analysis.data import build_campaign_baseline_windows
from promotion_analysis.did import holm_adjust
from promotion_analysis.economics import margin_on_shelf
from promotion_analysis.patterns import chi2_sf, cochran_q, inverse_variance_pool
from promotion_analysis.leaderboard import Z_POWER
from promotion_analysis.recommend import holdout_households


@pytest.mark.parametrize("x, df", [(3.841459, 1), (5.991465, 2), (7.814728, 3), (9.487729, 4)])
def test_chi2_sf_at_the_5_percent_critical_values(x, df):
    assert chi2_sf(x, df) == pytest.approx(0.05, abs=1e-6)


def test_margin_on_shelf():
    assert margin_on_shelf(0.30, 1.0) == pytest.approx(0.30)
    # the retailer takes in 90% of the shelf price: cost 0.7 * 0.9 of shelf
    assert margin_on_shelf(0.30, 0.90) == pytest.approx(0.37)


def test_inverse_variance_pool_and_cochran_q():
    pooled, se = inverse_variance_pool([1.0, 3.0], [1.0, 1.0])
    assert pooled == pytest.approx(2.0)
    assert se == pytest.approx(math.sqrt(0.5))
    q, p = cochran_q([1.0, 3.0], [1.0, 1.0])
    assert q == pytest.approx(2.0)
    assert p == pytest.approx(0.157299, abs=1e-6)


def test_holm_adjust_keeps_order_and_missing_values():
    p = pd.Series([0.01, 0.04, None, 0.03], index=list("abcd"))
    adjusted = holm_adjust(p)
    assert adjusted["a"] == pytest.approx(0.03)
    assert adjusted["b"] == pytest.approx(0.06)
    assert adjusted["d"] == pytest.approx(0.06)
    assert pd.isna(adjusted["c"])


def test_holdout_size_gives_the_planned_power():
    sd, effect, share = 1.0, 0.07, 0.2
    n = holdout_households(sd, effect, share)
    se = sd * math.sqrt(1 / (n * (1 - share)) + 1 / (n * share))
    assert effect / se == pytest.approx(Z_POWER)


def test_baseline_covers_the_basket_cycle_in_whole_windows():
    cycles = pd.DataFrame({"CAMPAIGN": [1, 2, 3, 4, 5], "n_households": [500, 500, 500, 500, 10],
                           "p75_gap": [12.5, 28.0, 28.4, 200.0, 60.0]})
    weeks, _ = build_campaign_baseline_windows(cycles, [1, 2, 3, 4, 5, 6])
    # one window if the basket is bought within 4 weeks; whole windows above; at most 12 weeks;
    # one window if the gap rests on too few households or is unknown
    assert weeks == {1: 4, 2: 4, 3: 8, 4: 12, 5: 4, 6: 4}
