# Retail Promotion Causal Analysis

Did 30 retail promotion campaigns actually cause extra sales, and did that extra margin pay
for the discounts? This project answers that with the Dunnhumby *The Complete Journey*
dataset.

It started as our team's entry to the POL2 Hackathon (Promotion Analysis & Optimization).
The notebook as it was submitted is kept under the tag
[`v0.1-hackathon-submission`](https://github.com/mahditaati/retail-promotion-causal-analysis/tree/v0.1-hackathon-submission).
What changed since then, and why, is in [`docs/CHANGES_SINCE_HACKATHON.md`](docs/CHANGES_SINCE_HACKATHON.md).

## Main findings

- 13 of the 30 campaigns can be measured. In the other 17, fewer than 10 targeted
  households are left to compare, mostly because the rest also had another campaign in
  the same weeks, and two overlapping campaigns cannot be told apart.
- None of the 13 shows a loss beyond chance, and only campaign 19 shows a lift and a
  profit beyond chance: 0.58 $ per household-week (95% CI 0.13 to 1.20), still significant
  once the 13 tests are taken into account (Holm p 0.013), with a baseline of 4, 8 or 12
  weeks. But it rests on 13 households, of which 6 bought the coupon products during the
  campaign and 1 redeemed a coupon.
- Pooled over the 10 campaigns that pass the pre-trend test, the effect is close to zero:
  profit 0.03 $ per household-week (95% CI −0.004 to 0.07).
- Campaign type, coupon depth, department, duration and the rise in display and mailer
  support do not separate good campaigns from bad ones, once the five tests are taken
  into account. Within a campaign, lighter and heavier buyers of its products do not
  differ either.
- Display and mailer support changed nearly alike for targeted and other households, so it
  does not explain the lifts.
- Most comparisons are small: in 7 of the 13 the smallest lift they could detect is half
  the baseline spend or more, so "no detectable lift" there does not mean no lift.
- Recommendation: re-test campaign 19's mechanic with a randomized 20% holdout before
  rolling it out, and stop running overlapping campaigns on the same households so that
  campaigns can be measured.

Full tables and figures: [`reports/results.md`](reports/results.md). Slides:
[`reports/presentation.pdf`](reports/presentation.pdf) (PowerPoint file next to it).

## The question

Higher sales during a campaign do not show that the campaign caused them. Some of the increase
would have happened anyway because of season, trend or price. Some may come from the retailer's
own products in the same category, and some may be purchases moved forward from the weeks after
the campaign. The analysis estimates what targeted households would have bought without the
campaign and judges each campaign on profit, not volume.

For each campaign:

1. Did sales of the promoted products go up because of the campaign?
2. Did it take sales from other products, or pull purchases forward?
3. Did the extra margin cover the cost of the discounts?
4. Which kinds of campaigns worked better, and what should run next?

Not attempted: differences between kinds of households beyond lighter and heavier buyers of
a campaign's products, calendar timing (the data numbers days but gives no dates),
and a budget split across campaigns; with one campaign showing a lift there is nothing to
split a budget over.

## Data

2,500 households over 102 weeks: about 2.6 million transactions, 30 campaigns of three types,
coupon and redemption records, a product hierarchy, and demographics for 801 households.
The data is not included here. See [`data/README.md`](data/README.md) for where to download it.

## Method

| Step | What the notebook does |
|---|---|
| Data audit | Checks the transaction file first. About 1% of rows hold 98.7% of all units, so raw quantity is not usable as a volume measure. |
| Treatment | One row per household and campaign. A household is treated if the campaign targeted it. Coupon redemption is an outcome, not the treatment. |
| Outcomes | Spend on the campaign's coupon products and on the rest of their category, before, during and after the campaign. The length of the after period is based on how often each product category is normally bought again, measured on the gaps between a household's purchases that none of its own campaigns overlaps, so no campaign-free period is needed. Windows end at the last day of data. |
| Estimation | Difference-in-differences. For each campaign, the change in targeted households' spend on its coupon products, from a baseline before the start to the campaign weeks, is compared with the same change for all households not targeted by this campaign. The baseline covers the usual gap between purchases of the campaign's coupon products (75th percentile, in whole 4-week windows from 4 to 12 weeks), so that it shows a household's normal rate of buying them. Both groups are the households that were in the panel over all the weeks compared, whatever they bought: one that bought nothing counts as zero spend, and one that joined late or left the panel is left out. A household with another campaign of its own during those weeks, the baseline included, is left out of both groups, because its change would mix two campaigns. Households are not matched on past spend: those picked for high past spend partly fall back later, and that fall would look like a lift. |
| Pooling | Campaign estimates are partially pooled within campaign type (empirical Bayes, DerSimonian-Laird), so small campaigns do not rank high by chance. Campaigns with fewer than 10 clean treated or control households get no estimate and are reported as not estimable. |
| Checks | Two tests for every campaign with its own estimate. A placebo test runs the same DiD on fake treatment groups drawn from the campaign's control households, to tell a real lift or profit from noise. It compares each estimate divided by its standard error, not the raw estimates: targeted households buy more and vary more than the others, so fake groups of control households would make the noise look smaller than it is. A pre-trend test asks whether the gap between targeted and other households stayed where it was in the baseline over the 4-week windows before it, as many as cover the campaign's length, tested together against the same placebo null, to catch groups that were already drifting apart. The comparisons on the rest of the category are also rerun at fake dates before the campaign. Every check, like the estimate, leaves out households with another campaign of their own in the weeks it compares; a check with fewer than 10 such households left is reported as not tested. A 50/50 split of households measures the winner's curse: campaigns are ranked on one half, and the top three are re-estimated on the other half, which played no part in choosing them; their lift and profit there are the expected numbers for a campaign picked as best. As robustness checks, each lift is also estimated with baselines of 4, 8 and 12 weeks, and with an adjustment for the household's spend level in the weeks before the baseline, in case heavy and light shoppers trend differently. Display and mailer support of the coupon products (`causal_data.csv`) is measured for every household from the stores it shops in, and each lift is re-estimated with its change as a covariate, to check that the lift is not in-store support seen more by targeted households. |
| Economics | Shelf price from the sales value plus the loyalty and coupon-match discounts recorded on each purchase, discount depth, break-even lift, incremental profit with bootstrap intervals, and ROI (profit per dollar of discount the retailer pays) with Fieller intervals. ROI is given only where that cost is clearly above 0; where it may be 0 or negative a ratio means nothing, and profit is the number to read. Profit is the retailer's: the margin on the extra spend, valued at shelf price, minus the extra discounts the retailer pays itself (the loyalty-card discount, its match on coupons and coupons on its own brand). Manufacturer coupons are not a cost, because the manufacturer pays them back; the profit if the retailer paid them too is shown as a sensitivity. The change in spend on the rest of the category (cannibalization or a halo) and spend after the campaign are reported but not counted: the same comparisons at fake dates, when nothing ran, find changes as large as the real ones or larger. Gross margin is not in the data and is assumed to be 30% of what the retailer takes in on a product, on average over all its sales. |
| Decision | A verdict for each campaign; a profit or loss counts as confirmed only if it holds after a Holm correction over the campaigns tested, and as likely otherwise. Next to it, the smallest lift and profit the comparison could detect (80% power). Totals per campaign over the households measured. Patterns by campaign type, coupon depth, department, campaign length and the rise in display and mailer support of the coupon products, pooled over the campaigns that pass the pre-trend test, with a test of whether the segments differ at all and a Holm correction over the five dimensions. Within each campaign, lighter and heavier buyers of its coupon products (split on their spend before the baseline), each with its own pre-trend test, and a test of whether their profit differs. A recommended next campaign with expected numbers from the held-out half and a randomized holdout sized from the data, and a stop list. |

Alternatives tried and rejected:

- **Matching controls on past spend** (propensity matching, the submitted method).
  Controls picked for a high past spend partly fell back later, and that fall showed up
  as lift: campaign 13 had a lift of 4.38 with matching and −0.72 without, at the stage
  of the analysis when matching was dropped.
- **Counting the rest-of-category and after-campaign changes in profit.** The same
  comparisons at fake dates, when no campaign ran, move as much or more, so they measure
  drift between heavy and light shoppers, not cannibalization or pulled-forward demand.

## Limitations

- **Margin is assumed.** Gross margin is not in the data. Profit uses 30%; the notebook
  also shows 20% and 40%, and the break-even share each campaign needs, which does not
  depend on any estimate.
- **Cannibalization and pulled-forward demand are reported, not counted.** We could not
  separate them from the drift between heavy and light shoppers, because the same
  changes appear at fake dates. Measured at the real dates, the pooled change in the rest
  of the category is −0.08 $ per household-week (SE 0.20). One campaign, 7, shows a fall
  beyond noise, but its coupon products did not gain, and its 14 targeted households were
  heavy buyers of the category before it, and controls who bought as much fell as well. If a
  campaign did take sales from other products, its profit here is too high.
- **Parallel trends are checked, not proven.** The pre-trend test can only show that
  treated and control households moved together before the campaign.
- **Totals cover the households measured.** Targeted households with another campaign in
  the same weeks are left out, because their change mixes two campaigns.
- **Not in the data:** fixed campaign costs, free goods and stockouts. Stockouts would
  bias the lifts toward zero.
- **In-store display and mailer support is store-wide.** Targeted and control households
  shop in the same stores, so its change from the baseline to the campaign differed by at
  most half a percentage point between them; adjusting the lifts for it moves each by at
  most 0.1 standard errors.
- Households in the panel with no trip in a window count as zero spend. Households that
  joined late or left during the weeks compared are not compared; a check that uses
  earlier or later weeks leaves out only the households it cannot use there.

## Repository structure

```
.
├── notebooks/
│   └── promotion_analysis.ipynb   # the analysis, step by step, with its results
├── src/promotion_analysis/        # the functions the notebook calls, one module per step
├── reports/                       # results.md, its figures and the slides (generated)
├── scripts/
│   ├── make_results.py            # writes reports/results.md from the notebook outputs
│   └── slides/                    # builds reports/presentation.pptx and .pdf (optional, Node.js)
├── tests/                         # formula checks and a DiD run on synthetic data
├── data/                          # Dunnhumby CSV files go here (not tracked)
├── docs/
│   ├── CHANGES_SINCE_HACKATHON.md # what changed after the submission
│   └── DEVELOPMENT.md             # how the parts fit, rerunning, making a change
├── pyproject.toml
└── requirements.txt
```

## Running it

Requires Python 3.12.

```bash
git clone https://github.com/mahditaati/retail-promotion-causal-analysis.git
cd retail-promotion-causal-analysis
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` also installs the code in `src/` as the package `promotion_analysis`.
Download the data into `data/`, then open `notebooks/promotion_analysis.ipynb` and run all
cells. Results and figures are written to `pipeline_output/`. The tests need no data:

```bash
python -m pytest
```

To rebuild the results page and the slides from a new run, or before changing the code, see
[`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md).

## Team

- Sarina Mahmoudi ([@sarina-mh](https://github.com/sarina-mh))
- Mohammad Mahdi Taati ([@mahditaati](https://github.com/mahditaati))
- Zahra Rahmani ([@ThereIsNoZera](https://github.com/ThereIsNoZera))

## License

Copyright (c) 2026 Sarina Mahmoudi, Mohammad Mahdi Taati and Zahra Rahmani. All rights reserved.
The code is published for viewing only and is not licensed for reuse. The Dunnhumby data is not
included and remains under Dunnhumby's terms.
