
# CFO memo: Night Owl (00:00–04:00 IST) and free delivery

**To:** CFO  **From:** Data Analytics  **Re:** Do night deliveries make or lose money?  **Date:** 27 Dec 2026

Do not roll out night delivery as it stands, and do not make free delivery permanent.

1. **Pause night service in Gurugram and Hyderabad.** Each night order loses ₹50.65–₹52.14 before refunds (−₹53.49 to −₹54.67 after 22% refund reversal), driven by ~23 orders per store-night against ~46–48 needed to break even.
2. **Hold Bengaluru and Mumbai at night.** Both are still negative pre-refunds (−₹1.77 and −₹9.41 per order; −₹4.69 and −₹12.34 after 22% refund reversal). Overall night stores average **32.7 orders per store-night** vs. **47.2** to break even (**50.1** after 22% refund reversal) — specifically **Bengaluru 45.0 vs. 46.6**, **Mumbai 40.1 vs. 47.9**, **Gurugram 23.4 vs. 48.2**, and **Hyderabad 22.6 vs. 46.3**. Expand or continue only if city volume clears breakeven or store cost falls.
3. **End the free-delivery offer at night.** It lifts night orders per user but reduces night margin per assigned user: −₹12.48 on variable margin, −₹19.17 fully loaded. The lift is not significant from week 7 and is zero by week 8.

## Evidence

**1. Nights lose money because of fixed store cost.** Over 8 weeks (28 Sep – 22 Nov 2026), night orders earned **−₹21.52** contribution margin per order vs. **+₹97.17** for day orders — a total night loss of **₹6.32 lakh**. Fixed night store cost totals **₹20.61 lakh** across 16 night-enabled stores (4 per city × 56 nights = 896 store-nights), or **₹70.23 per night order**. Before store cost, nights earn **+₹48.71 per order**, so profitability hinges on reaching ~47.2 orders per store-night (currently 32.7 overall).

**2. Free delivery raises frequency among existing buyers but lowers margin.** Night orders per assigned user rose **+14.85%** (95% CI +10.3% to +19.4%, p < 0.001). Conversion (≥1 night order) rose by only **+0.35 pp** (21.5% vs. 21.2%, 95% CI −0.43 to +1.14 pp — not significant), and AOV was flat (+₹0.99, 95% CI −₹4.19 to +₹6.18). All of the lift came from frequency among existing night buyers (+0.40 orders/buyer). Even before fixed store cost, which does not change with the offer, night variable margin per assigned user fell by **−₹12.48** (₹27.82 vs. ₹40.30, 95% CI −₹14.16 to −₹10.80, about ₹2.63 lakh over 8 weeks). Including allocated store cost (₹52.40 vs. ₹45.70 per user), the fall is −₹19.17 (about ₹4.04 lakh).

**3. The lift decays after week 2 and is no longer significant from week 7.** Lift started at **+36.6%** in week 1 (+27.2% week 2), dropped to **+12.1%** in week 3, stayed statistically significant through week 6 (**10.2%–14.4%**, p ≤ 0.011, 95% CIs above zero), and became insignificant from week 7 onward (**+7.5%**, p = 0.062; week 8: **−0.03%**, 95% CI −7.5% to +7.4%, p = 0.99).

## Risks and limits

- **Store cost is a cost-sheet assumption.** ₹2,300 per store-night is taken from `cost_sheet.json`, not audited store accounts. Confirm actual night staffing and utility costs before permanently closing stores.
- **Refunds are excluded from headline CM to match Q6.** Night refund rate is **2.72%** vs. **1.81%** for day. Netting a **22% goods-margin reversal** (if stock is recovered) moves Night CM from −₹21.52 to **−₹24.36/order** (total loss **₹7.15 lakh**; Day: ₹97.17 to **₹94.88/order**) and lifts overall breakeven from **47.2** to **50.1 orders/store-night**. A **100% GMV write-off** (spoiled/unrecovered stock) pushes Night CM to **−₹34.44/order** (total loss **₹10.11 lakh**; **64.3 orders/store-night** to break even; Day: **₹86.76/order**).
- **Uniform city cost rates.** Packaging (**₹7/order**) and hourly rider payouts (avg **₹34.81 Day**, **₹58.00 Night**) use the same rate card in all 4 cities in the cost sheet; real-world city wage differences could shift Bengaluru vs. Mumbai rankings.
- **Eight weeks is short.** High night repeat rate (**85.72%**, 7,687 of 8,968 customers with ≥2 orders) may reflect already-loyal users rather than habit built by the promo.
- **Close city rankings.** Bengaluru is within ~1.6 orders/store-night of pre-refund breakeven (45.0 vs. 46.6), and Gurugram vs. Hyderabad differ by only ₹1.49/order (−₹50.65 vs. −₹52.14).

## What would change the decision

Keep or reopen night service in a city only if sustained night volume reaches **~47–50 orders per store-night** (depending on refund recovery) or store cost per night drops enough for positive CM at current volume. Any future night promo should test a minimum basket threshold or partial delivery fee rather than an unconditional waiver, evaluated on **variable CM per assigned user** rather than order volume.
