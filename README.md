# Zippto Night Owl: margin audit

## Files


| File                     | Purpose                                                                                              |
| -------------------------- | ------------------------------------------------------------------------------------------------------ |
| `build_data.py`          | Cleans the raw data and writes every output table. Run: `python build_data.py --data data --out .`   |
| `analysis.ipynb`         | Runs the pipeline step by step with reasoning. Run top to bottom after placing raw files in `data/`. |
| `app.py`                 | Streamlit dashboard (M5). Run: `python -m streamlit run app.py`                                      |
| `dashboard_summary.csv`  | City × hour band × week × group table (incl. refund-adjusted CM columns) used by the dashboard    |
| `experiment_weekly.csv`  | Weekly and overall night-order lift with 95% CIs and p-values (M4)                                   |
| `experiment_summary.csv` | Conversion, frequency, AOV and margin per user, with CIs (M4)                                        |
| `customer_night.csv`     | Per-customer city, night orders and margin (repeat rate & experiment denominator)                    |
| `answers.csv`            | The 12 answers with the query used for each (M3)                                                     |
| `cleaning_log.json`      | Row counts at each cleaning step (M1) and cost-sheet parameters                                      |
| `cfo_memo.md`            | One-page decision memo (M6)                                                                          |
| `AI_judgment.md`         | AI use, verification checks and concrete errors caught (M7)                                          |
| `data/`                  | Raw input files (excluded from git via `.gitignore`)                                                 |

## Key definitions

- **Night:** orders placed 00:00–03:59 IST. **Since launch:** orders on or after 28 Sep 2026 IST.
- **Net revenue:** 22% × (GMV − discount) + delivery fee.
- **Store cost:** ₹2,300 per night-enabled store per night (4 stores/city × 56 nights = 896 store-nights), spread across that store-night's delivered night orders. All 896 store-nights have orders.
- **Refunds:** rows with suffix `-R`, linked to the original order and attributed to its date, city, hour band and group.
- **Lift:** orders per assigned user, free delivery vs control. Welch t-test.

## Known limits & assumptions

- **Store cost assumption:** ₹2,300/store-night is taken from `cost_sheet.json` and not verified against store accounts. Breakeven requires **~47.2 orders/store-night** (vs. **32.7** actual overall; Bengaluru 45.0 vs. 46.6, Mumbai 40.1 vs. 47.9).
- **Refund sensitivity:** Headline `CM / order` excludes refunds to match Q6. Reversing 22% of refunded GMV moves Night CM from −₹21.52 to **−₹24.36/order** (Day: ₹97.17 to **₹94.88/order**) and breakeven to **50.1 orders/store-night**. A 100% GMV write-off moves Night CM to **−₹34.44/order** (**64.3 orders/store-night**).
- **Uniform city costs:** Packaging (**₹7/order**) and hourly rider payouts (avg **₹34.81 Day**, **₹58.00 Night**) use the same rate card across all 4 cities in the cost sheet.
- **Short window:** The experiment covers 8 weeks only.

## Submission links

* Repo: [midnight-grocery-margin-audit](https://github.com/bhaveshduse/midnight-grocery-margin-audit)
* Live dashboard: [night-owl-audit.streamlit.app](https://night-owl-audit.streamlit.app/)
* Report: [cfo_memo.docx](https://docs.google.com/document/d/16mybad9jyw6LKoQ0uv5zo6rJI2hHldO3l5W21KvN0IQ/edit?usp=sharing)
