# Development guide

For anyone who changes the analysis, reruns it or updates the reports. The
[README](../README.md) says what the project finds and how to run the notebook; this
file says how the parts fit together and how to change one without breaking the others.

## How the parts fit together

```
data/*.csv                         Dunnhumby files (not tracked, see data/README.md)
   │
   ▼
notebooks/promotion_analysis.ipynb calls the functions in src/promotion_analysis/
   │
   ▼
pipeline_output/                   33 tables and figures (not tracked)
   │
   ├── scripts/make_results.py ──► reports/results.md, reports/figures/
   │
   └── scripts/slides/build.sh ──► reports/presentation.pptx, reports/presentation.pdf
```

The notebook holds no analysis code of its own: each section imports one step from the
package, runs it and writes its tables. Everything under `reports/` is generated from
`pipeline_output/`; nothing there is edited by hand.

## Where each step lives

| Notebook section | Module | Writes to `pipeline_output/` |
|---|---|---|
| Data: reference tables and repurchase cycles | `data.py` | `repurchase_cycles_by_commodity.csv` |
| Length of the baseline and of the window after | `data.py` | `campaign_window_lengths.csv` |
| Outcomes per household and campaign | `outcomes.py` | `universal_outcomes.csv` |
| Difference-in-differences per campaign | `did.py` | `episode_table_with_outcomes.csv`, `campaign_did_results.csv`, `pooled_campaign_effects.csv`, `placebo_null_distribution.csv`, `pretrend_by_window.csv`, `baseline_sensitivity.csv` |
| Display and mailer support | `instore.py` | `display_mailer_check.csv`, `display_mailer_support_by_campaign.csv` |
| Cost: coupon depth and break-even | `economics.py` | `campaign_margin_economics.csv` |
| Where the extra sales came from, and profit | `economics.py` | `fake_date_checks.csv` |
| Winner's curse: a held-out half | `selection.py` | `post_selection_held_out.csv` |
| Profit intervals and ROI | `bootstrap.py` | `roi_bootstrap_fieller_intervals.csv` |
| Leaderboard and verdicts | `leaderboard.py` | `master_campaign_leaderboard.csv` |
| Patterns across campaigns | `patterns.py` | `campaign_level_patterns.csv`, `campaign_pattern_discovery.csv`, `campaign_pattern_tests.csv` |
| Lighter and heavier buyers | `segments.py` | `segment_effects.csv`, `segment_differences.csv`, `segment_pooled_difference.csv` |
| Next campaign, holdout and stop list | `recommend.py` | `recommended_next_campaign_profile.csv`, `holdout_design.csv`, `stop_list.csv` |
| Figures | `plots.py` | `fig_*.png` |

`config.py` holds the file names and the window settings. The other analysis settings are
function arguments with their defaults, so a call in the notebook shows what it uses:

| Setting | Value | Where |
|---|---|---|
| Fewest clean treated or control households for an estimate or a check | 10 | `min_households` in `did.py`, `instore.py`, `segments.py` |
| Baseline windows | whole 4-week windows, 4 to 12 weeks | `Config.pre_window_weeks`, `Config.max_baseline_weeks` |
| Placebo draws per campaign | 2,000, seed 42 | `n_draws_per_campaign`, `seed` in `did.py` |
| Bootstrap resamples | 2,000, seed 42 | `bootstrap_roi_intervals` |
| Gross margin | 30%, with 20% and 40% as scenarios | `economics.py`, `bootstrap.py`, `recommend.py` |
| Power for the smallest detectable effect and the holdout | 80% at 5% two-sided | `Z_POWER` in `leaderboard.py` |
| Holdout share | 20% | `generate_campaign_recommendations` |

## Rerunning everything

From the repository root, with the virtual environment active and the data in `data/`:

```bash
python -m pytest
jupyter nbconvert --to notebook --execute --inplace notebooks/promotion_analysis.ipynb
jupyter nbconvert --to notebook --inplace --ClearMetadataPreprocessor.enabled=True \
    --ClearMetadataPreprocessor.clear_notebook_metadata=False notebooks/promotion_analysis.ipynb
python scripts/make_results.py
bash scripts/slides/build.sh
```

- The tests need no data and take about 20 seconds.
- The notebook takes one to two minutes and saves its outputs in place, so the committed
  notebook shows the results of the code next to it. The second command removes the run
  times Jupyter stores in each cell; without them, rerunning unchanged code on the same
  data gives a notebook identical to the committed one.
- `make_results.py` rewrites `reports/results.md` and copies the figures it shows.
- The slides are optional. They need Node.js 18 or later (the script installs the pinned
  `pptxgenjs` on first use) and, for the PDF, LibreOffice or Microsoft PowerPoint. Without
  either, the script still writes the `.pptx` and says the PDF was not updated.

If the notebook stops with `No such file or directory` for a Python path, a Jupyter kernel
registered for your user points to an environment that no longer exists. Run
`jupyter kernelspec list` and remove or re-register the `python3` kernel shown there.

## Making a change

1. Run the tests and keep a copy of the current outputs:
   `cp -r pipeline_output /tmp/before`.
2. Change the code in `src/promotion_analysis/`. Notebook cells only call functions and
   print or save their results; logic goes into the package.
3. Add or update a test. The DiD tests in `tests/test_did.py` build synthetic households
   whose true effect is known; a new estimator or check should be tested the same way,
   including the case with too few households.
4. Rerun the notebook and compare: `for f in pipeline_output/*; do cmp -s "$f" "/tmp/before/${f#pipeline_output/}" || echo "$f"; done`.
   Only the files your change should touch may differ. The same code on the same data
   gives byte-identical outputs, because every random draw is seeded; a difference you did
   not expect is a bug to explain, not noise.
5. Run `scripts/make_results.py`. The page states some findings in words, for example
   which campaigns show a lift. Each such statement is checked against the outputs; if
   your change makes one untrue, the script stops and names it. Rewrite that text in the
   script, then run it again.
6. The README's *Main findings* and `docs/CHANGES_SINCE_HACKATHON.md` quote numbers by
   hand. Check them against the new `reports/results.md`.
7. Rebuild the slides if any number on them changed.
8. Before committing the notebook, check it holds no local paths:
   `grep -c "/Users/\|/home/" notebooks/promotion_analysis.ipynb` should print 0.

## Rules the analysis follows

- **Decide the rule before seeing the result.** Thresholds, window lengths and test
  choices are fixed from the data's structure or from the literature, then the estimate is
  run. A choice that changes a result is recorded with its reason in
  `docs/CHANGES_SINCE_HACKATHON.md`.
- **Too little data gives an answer, not a crash.** A campaign or check with fewer than 10
  clean households on either side is reported as not estimable or not tested. Optional
  input (`causal_data.csv`) that is missing skips its step with a message.
- **Every reported number comes from `pipeline_output/`.** `results.md` and the slides
  read the tables; nothing is copied into them by hand.
- **A surprising result is checked before it is reported.** Campaign 7's fall in the rest
  of its category, for example, is explained in the results page by its households'
  heavy buying before the campaign, after checking controls who bought as much.
- **Comments say what the code does and why.** The history of a change belongs in the
  commit message and in the change record, not in the code. Docstrings must match what the
  function does now.

## Versions and history

- `v0.1-hackathon-submission`: the notebook as submitted at the hackathon.
- `v1.0`: the revised analysis described in the README.
- Pushed history is never rewritten. Commit subjects are short imperative sentences
  starting with a capital letter.
