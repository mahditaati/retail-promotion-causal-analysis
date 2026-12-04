# Results

All numbers below come from one run of `notebooks/promotion_analysis.ipynb` and the
tables it writes to `pipeline_output/`. Money is in dollars of what the retailer
receives (`SALES_VALUE`). "Per household-week" means per targeted household that was
measured, per week of the campaign. Gross margin is not in the data. It is assumed to
be 30% of what the retailer takes in on a product.

## Summary

- **13 of 30 campaigns can be estimated.** The other 17 have fewer than 10
  clean treated households. Most of their targeted households had another campaign in
  the four weeks before or during, and those households cannot be used.
- **One campaign shows a lift beyond chance: campaign 19.** Its lift p-value is
  0.001 (Holm-adjusted 0.013). Its profit is
  0.65 $ per household-week (95% CI
  0.22 to 1.16), but it rests on 16
  households. After a Holm correction over 13 campaigns it is not significant
  (p 0.101). Verdict: likely profit.
- **No campaign shows a loss beyond chance.** 11 campaigns show no lift that the
  placebo test can tell from noise. Campaign 2 fails the pre-trend test.
- **Pooled over the 12 campaigns that pass the pre-trend test**, the lift is
  0.096 (SE 0.055) and the profit is
  0.033 (95% CI −0.003 to 0.068)
  $ per household-week: close to zero.
- **The three largest campaigns** (8, 13, 18) have profit totals of −1,074,
  −1,055 and −459 $ over the households
  measured. All three intervals include zero.
- **No kind of campaign does better than another.** Type, coupon depth, department and
  duration do not separate the campaigns.
- **Next step:** re-test campaign 19's mechanic with a randomized holdout. Stop running
  overlapping campaigns on the same households, so that campaigns can be measured.

## Campaigns with an estimate

| Campaign | Type | Households measured of targeted | Weeks | Sales lift, shrunk | Sales lift, own DiD (95% CI) | Profit $/household-week (95% CI) | Profit total $ (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|
| 19 | TypeB | 16 of 130 | 4.7 | 0.16 | 2.38 (0.67 to 4.08) | 0.65 (0.22 to 1.16) | 49 (17 to 88) | likely profit |
| 29 | TypeB | 77 of 118 | 7.7 | 0.17 | 0.27 (−0.08 to 0.63) | 0.14 (0.03 to 0.26) | 81 (16 to 156) | no detectable lift |
| 22 | TypeB | 18 of 276 | 4.7 | 0.12 | 0.41 (−0.50 to 1.32) | 0.10 (−0.04 to 0.28) | 9 (−3 to 24) | no detectable lift |
| 5 | TypeB | 68 of 166 | 5.0 | 0.12 | 0.23 (−0.26 to 0.72) | 0.07 (−0.08 to 0.22) | 22 (−28 to 76) | no detectable lift |
| 26 | TypeA | 310 of 332 | 5.9 | 0.17 | 0.33 (−0.05 to 0.71) | 0.06 (−0.07 to 0.19) | 104 (−135 to 343) | no detectable lift |
| 4 | TypeB | 35 of 81 | 4.7 | 0.14 | 0.17 (−0.05 to 0.39) | 0.04 (−0.03 to 0.11) | 6 (−5 to 18) | no detectable lift |
| 30 | TypeA | 260 of 361 | 6.7 | 0.07 | 0.03 (−0.35 to 0.40) | 0.03 (−0.11 to 0.16) | 54 (−184 to 284) | no detectable lift |
| 2 | TypeB | 12 of 48 | 4.7 | 0.04 | 0.02 (−0.21 to 0.25) | 0.03 (−0.04 to 0.11) | 1 (−2 to 6) | fails pre-trend test |
| 7 | TypeB | 16 of 198 | 5.0 | 0.03 | 0.02 (−0.16 to 0.20) | 0.01 (−0.06 to 0.08) | 1 (−5 to 6) | no detectable lift |
| 18 | TypeA | 489 of 1,133 | 8.0 | 0.08 | −0.18 (−1.49 to 1.13) | −0.12 (−0.55 to 0.28) | −459 (−2,155 to 1,105) | no detectable lift |
| 9 | TypeB | 33 of 176 | 4.7 | −0.07 | −0.36 (−0.80 to 0.09) | −0.14 (−0.31 to 0.02) | −21 (−48 to 3) | no detectable lift |
| 8 | TypeA | 640 of 1,076 | 7.0 | 0.06 | −0.46 (−1.52 to 0.60) | −0.24 (−0.57 to 0.09) | −1,074 (−2,548 to 381) | no detectable lift |
| 13 | TypeA | 597 of 1,077 | 6.9 | 0.06 | −0.84 (−2.17 to 0.50) | −0.26 (−0.70 to 0.16) | −1,055 (−2,878 to 675) | no detectable lift |

How to read the table:

- **Sales lift, shrunk** is the campaign's own DiD pulled toward the mean of its
  campaign type. The pull is strongest for small, noisy campaigns. For example,
  campaign 19's own estimate of 2.38 becomes 0.16.
- **Profit** comes from each campaign's own households, not shrunk.
- **Totals** are per-week numbers times the households measured and the weeks of the
  campaign. Targeted households that had another campaign in the same weeks are not
  measured, so they are not in the totals.
- **Verdict:** a profit or loss is *confirmed* only if it holds after a Holm correction
  over the 13 campaigns. Otherwise it is *likely*.
- **Campaign 29's profit interval is above 0, but its lift is not.** The lift is inside
  the placebo null (p 0.11). The bootstrap interval only counts noise
  from which households were sampled. The placebo shows how far this design moves with
  no campaign at all. A profit without a lift beyond that noise is not counted.

Campaigns that cannot be estimated (clean treated households of targeted): 1 (2 of 13), 3 (0 of 12), 6 (1 of 65), 10 (8 of 123), 11 (4 of 214), 12 (6 of 170), 14 (4 of 224), 15 (0 of 17), 16 (9 of 188), 17 (0 of 202), 20 (9 of 244), 21 (6 of 65), 23 (8 of 183), 24 (6 of 100), 25 (5 of 187), 27 (1 of 12), 28 (2 of 17).

![Campaigns by profit](figures/fig_leaderboard_top_bottom.png)

## Checks

- **Placebo test.** The same DiD runs 2,000 times per campaign on fake treated groups
  drawn from the controls. It compares estimate / SE. Lift detected: campaign
  19 only.

  ![Placebo null](figures/fig_placebo_distribution.png)

- **Pre-trend test.** The design is rerun with a start date four weeks earlier.
  Campaign 2 fails.
- **Level-adjusted DiD.** The DiD is adjusted for each household's earlier spend
  level. It correlates 0.996 with the plain DiD. The largest shift is
  0.38 SE.
- **Winner's curse.** Campaigns are ranked on a random half of the households. The
  top three (29, 5, 4) promised a lift of 0.249. On the other half they gave
  0.140 (SE 0.175) and a profit of 0.070
  (SE 0.056) $ per household-week. That is what to expect from a
  campaign picked as best.

  ![Winner's curse](figures/fig_winners_curse.png)

- **Rest of the category and the weeks after.** Both are measured with their own DiD:
  a fall in other products of the category during the campaign, and a dip after it.
  Both are rerun at fake dates before the campaign, when nothing ran. There, the
  rest-of-category change fails in 2 of 13 campaigns
  (29, 7). The post-window change fails in
  5 of 13 (8, 18, 29, 4, 7). Heavy and light
  shoppers drift apart on the category over a few months. So these changes are
  reported in `fake_date_checks.csv` but not counted in profit. Campaign 8 is the
  largest with a full post window. Its treated households show no clear dip after the
  campaign, compared with the controls:

  ![Category spend around campaign 8](figures/fig_post_window_campaign_8.png)

## Cost

**Break-even share.** This is the share of coupon units that must be extra purchases
for the retailer's margin to cover the discount it pays. It needs no estimate.

- For 8 campaigns (1, 5, 6, 7, 10, 15, 16, 19) the retailer pays
  none of the coupon discount: manufacturers pay all of it back. Campaign 19 is one of
  them, so any extra sale it makes adds margin.
- Campaigns 2 and 28 could not earn their discount back
  even if every unit were extra. But this rests on
  7 and 1 redeemed coupon units,
  too few to act on.

![Break-even share](figures/fig_breakeven_kappa.png)

![Coupon depth and profit](figures/fig_discount_depth_scatter.png)

## Patterns

Do the segments of a dimension differ? Cochran's Q over the campaigns that pass the
pre-trend test:

| Dimension | Segments | p, lift | p, profit |
|---|---|---|---|
| campaign type | 2 | 0.97 | 0.51 |
| discount depth bin | 2 | 0.66 | 0.78 |
| dominant department | 2 | 0.57 | 0.85 |
| duration bin | 2 | 0.52 | 0.51 |

None does, so no segment is recommended.

![Pooled profit by segment](figures/fig_pattern_segments.png)

## Recommendation

**Re-test campaign 19's mechanic, with a randomized holdout.** Do not roll it out yet.
The mechanic:

- TypeB, coupons mostly on DRUG GM
- customers save 15% of the shelf price on redeemed units
- the retailer pays 0% of that discount
- 33 days

**Expected profit:** 0.070 $ per household-week
(SE 0.056). This is the held-out figure for a campaign picked
as best, not campaign 19's own estimate.

**Holdout size.** Hold out 20% of targeted households at random. Neither group gets
another campaign in the four weeks before or during. To detect that profit with 80%
power at the 5% level:

| Spread taken from | SD of weekly profit change | Targeted households | Held out |
|---|---|---|---|
| campaign 19 | 1.00 | 9,994 | 1,999 |
| TypeA (median of 5) | 3.99 | 158,728 | 31,746 |
| TypeB (median of 8) | 0.43 | 1,819 | 364 |

Campaign 19 targeted 130 households, so a test on its spread needs a
far larger audience.

**Stop:** 17 of 30 campaigns cannot be evaluated because their households
overlapped with other campaigns. Stop running overlapping campaigns on the same
households.
