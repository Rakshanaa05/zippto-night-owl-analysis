# Zippto Night Owl | Should overnight delivery expand?

[Live dashboard](https://zippto-night-owl-rakshanaa05.streamlit.app/) · [Business report](Zippto_Night_Owl_Report.pdf) · [CFO memo](Zippto_CFO_Memo.pdf) · [Analysis notebook](Zippto_Night_Owl_Analysis.ipynb) · [Python analysis](Zippto_Analysis.py)

**Recommendation** — Restore the ₹25 fee, keep Bengaluru open and give Mumbai four weeks to reach break-even. Before pausing Gurugram and Hyderabad, confirm how much of each night shift's cost would actually disappear.

Across 56 nights from 28 September to 22 November 2026, Zippto delivered 29,343 night orders and lost ₹6.32 lakh in contribution. Free delivery increased night orders per assigned user by 14.85% while reducing contribution before store costs by ₹12.48 per assigned user. The higher order count came at a cost.

## Try the decision in under a minute

1. Open **Performance** and select Hyderabad in the city ranking. Drill down to a store or click a week to inspect the delivered orders behind each figure.
2. Open **Profitability simulator** and select **Two-city pilot**. The model applies the ₹25 fee in Bengaluru and Mumbai. With all eight closed stores' night costs eliminated, the estimated contribution is **+₹63,505**.
3. Move **Closed shift cost saved** to **50%**. The estimate falls to **−₹4,51,695**. The pilot needs to save about **93.84%** of the closed shifts' costs for the remaining network to break even. Closing stores can improve the result even when the network still loses money.
4. Change the fee, rider cost, order volume or active stores. **Save scenario CSV** exports the assumptions and city results. **Reset to actuals** returns to the observed mix. The two tabs keep their settings independently.

## Eight-week contribution

| Policy | Active night stores | Contribution after shift costs |
| --- | ---: | ---: |
| Observed mix | 16 | −₹6,31,513 |
| Free for everyone | 16 | −₹8,92,316 |
| Paid for everyone | 16 | −₹3,68,266 |
| Paid in Bengaluru and Mumbai, full shift savings elsewhere | 8 | +₹63,505 |

Only the first row is observed. Each rollout scales the selected experiment group's orders and earnings by the ratio of all assigned users to that group's assigned users. The free group has 21,098 users and the control group has 20,902. Both include people who placed zero orders.

For each delivery, contribution before shifts equals 22% of GMV after discounts, plus the delivery fee, less ₹7 for packaging and the rider cost. Night riders cost ₹58 per order. Each open night shift costs ₹2,300. A closed store loses its orders and retains the unsaved portion of the shift cost.

The simulator holds basket mix fixed. A fee edit leaves volume unchanged until the user adjusts demand. The model excludes migration between stores, daytime spillovers, one-time closure charges and corporate overhead. These scenarios illustrate sensitivity to assumptions. They do not predict how customers will respond to new prices.

## Reproduce the results

Open `Dashboard.html` directly for an offline view. It contains aggregated data. To run the same interface in Streamlit, use Python 3.12 in the repository folder.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

To reproduce all 12 answers and rebuild the dashboard, use the original Zippto Night Owl v1.1 challenge ZIP with its original CSV and JSON files. Substitute the local path if needed.

```sh
python -m pip install scipy
python Zippto_Analysis.py "1797833337810-zippto_night_owl_v1.1.zip"
python build.py "1797833337810-zippto_night_owl_v1.1.zip"
```

The analysis prints the audit and business results. The build checks the cleaned counts, weekly totals, experiment lift and four scenario totals, then regenerates `Dashboard.html` from `template.html`.

## Measurement notes

- Deduplicate by order ID, exclude test orders, convert legacy POS timestamps from UTC to IST and derive city from the store record. Night runs from midnight up to 04:00 IST.
- Match negative refunds to their original delivered orders before calculating net GMV. Average order value uses gross delivered GMV. On-time delivery includes orders that arrived exactly at the promised time.
- Repeat buyers placed at least two orders within the selected scope. Recalculate distinct buyers for every filter combination. The experiment panel always uses the full assignment population.
- Historical margin spreads the fixed cost of each store-night across its orders before filtering by group. The simulator calculates shift costs separately so that each scenario pays for its chosen operating schedule once.
- The business report documents the AI-assisted analysis and checks. ChatGPT also assisted with the simulator implementation and scenario tests.
