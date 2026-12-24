# Zippto Night Owl

## Open the dashboard

Extract the archive, then double-click **Dashboard.html**. It opens offline and contains precomputed summaries. No customer IDs or individual orders are included. The default view covers the eight weeks from 28 September through 22 November 2026, from midnight to 04:00 IST.

1. Check the default totals of 29,343 deliveries, an 85.72% repeat rate and a loss of ₹21.52 per order.
2. Select **Hyderabad** in the ranking to see its stores. Select a store to inspect weekly results. Use the location links above the metrics to go back.
3. Pick a week on the chart, or use the week menu. Selecting the same bar again restores the eight-week view. The trend always shows all weeks for context.
4. Switch between free delivery and control, or change the time band. Changing city or time band clears the store selection. **Download CSV** exports the visible table. **Reset filters** restores the night view.

The bottom experiment panel stays fixed. Its denominator includes all 42,000 assigned users. Free delivery increased orders per assigned user by 14.85% across eight weeks. The weekly estimate fell from 36.57% to −0.03%. The final week alone cannot establish a lasting effect.

## Run with Streamlit

Use Python 3.12. Open a terminal in the extracted folder and run

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Streamlit embeds the same offline dashboard. To deploy with Streamlit, place app.py, Dashboard.html and requirements.txt together at the repository root. Choose app.py as the entry point. Keep the build script, template and README for reproducibility. A local preview is private until you publish it.

## Rebuild from the challenge dataset

Use the original Zippto Night Owl v1.1 archive supplied with the challenge. Keep the original CSV files at the root of the input ZIP. The smaller Colab export lacks customer IDs and assignment data. It cannot independently reproduce every filter combination.

```sh
python build.py "1797833337810-zippto_night_owl_v1.1.zip"
```

The script replaces Dashboard.html. It checks the raw and clean row counts, repeat buyers, average day and night margins, weekly totals and overall experiment lift. The source archive is only needed to rebuild.

## Calculation notes

- Keep the first occurrence of each order ID, exclude tests, convert legacy POS timestamps from UTC to IST and map city from store ID. Use the delivered order's timestamp for the period and match refund rows by removing the trailing -R.
- Gross GMV is delivered order value. The net measure includes negative refunds. AOV uses gross GMV. Repeat buyers placed at least two orders in the selected scope. Rates use unique buyers for that scope and cannot be added across stores.
- On-time means actual minutes were at most the promised minutes. Margin uses the supplied 22% goods margin after discount, delivery fees, hourly rider costs, ₹7 packaging and ₹2,300 for each enabled store-night. Each active night splits fixed costs across its own orders before group filtering. The schedule includes 16 stores for 56 nights. All 896 store-nights had orders in this dataset. If an enabled night has no orders, the code retains its cost and apportions it by overall assignment shares for group reporting.
- The experiment panel uses unrounded group means. Different numbers of users were assigned to free delivery (21,098) and control (20,902). Group counts in filtered operational views refer to actual orders by assigned users.
- L means lakh (100,000) and Cr means crore (10,000,000). CSV money values are in rupees.
