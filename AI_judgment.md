# AI judgment (M7)

**Where AI helped.** I used an AI assistant to draft the cleaning rules (city spelling map, UTC-to-IST conversion, duplicate and test handling), the pandas and SQL for the 12 answers, the Streamlit dashboard code, and the structure of the CFO memo. It was fastest for turning the written cost model into reproducible code and spotting UI/layout improvements.

**How I checked it.** I did not accept any number on the assistant's word. I reconciled every answer from the raw `orders.csv` through a standalone script (`build_data.py`), checked the dashboard totals against the notebook, and traced any mismatch back to the exact row or rule. For the experiment, I ran an SRM check (χ² = 0.91, p = 0.34), verified city balance, and recomputed the lift and 95% confidence intervals from per-user counts rather than order totals.

**Where it was wrong.**

1. *Hardcoded store counts:* An earlier draft of `app.py` hardcoded 5, 4, 4, and 3 night-enabled stores across the four cities instead of reading `stores.csv`, which has **4 night-enabled stores in every city**. That error shifted about ₹1.3 lakh of store cost into or out of Bengaluru and Hyderabad, and made Gurugram look like the worst night city. The correct answer is **Hyderabad (−₹52.14/order)**.
2. *Refund timestamp attribution:* An earlier notebook query grouped `REFUNDED` rows by their own timestamp rather than linking their `-R` order ID back to the original order. Because refunds are stamped after the original order—sometimes crossing midnight into the next hour band—late-evening day refunds spilled into the 00:00–04:00 bucket, inflating the night refund rate from **2.72%** to **3.71%** (and shrinking day from **1.81%** to **1.66%**).

I fixed both by reconciling directly against `stores.csv` and joining `-R` rows to their parent order in `build_data.py`.

**What I would do differently.** Inspect sample rows for every `status` value (especially `REFUNDED`) before writing aggregations, load all constants from source files instead of hardcoding them, and verify headline metrics with an independent script from the start.
