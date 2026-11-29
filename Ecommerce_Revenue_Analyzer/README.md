# E-Commerce Revenue Leakage and Customer Profitability Analyzer

Beginner-friendly demo built with Python, Pandas, SQLite, Streamlit, and Matplotlib.

## Requirements
- Python 3.10 or newer
- VS Code
- Internet only for the initial package installation

## Run in VS Code (Windows)
1. Extract this folder.
2. Open the `Ecommerce_Revenue_Analyzer` folder in VS Code.
3. Open Terminal > New Terminal.
4. Create a virtual environment:
   ```powershell
   py -m venv .venv
   ```
5. Activate it:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, use:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```
6. Install packages:
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
7. Start the dashboard:
   ```powershell
   python -m streamlit run app.py
   ```
8. Your browser should open a local Streamlit page. If it does not, copy the `Local URL` shown in the terminal (usually `http://localhost:8501`).

## Input files
- `data/orders.csv`: order status, customer segment, campaign, discounts, refunds, and delivery status.
- `data/order_items.csv`: products, quantities, prices, and item-level refunds.
- `data/product_costs.csv`: estimated unit cost for each product.

## Output files
The app creates cleaned CSVs, an item-level reconciled dataset, order-level summaries, product/customer/campaign summaries, a data-quality exception report, and labelled PNG charts in `outputs/`.

## Revenue definitions
- Gross sales = quantity × unit price, before discounts/refunds.
- Discount = gross sales × order discount percentage.
- Net revenue = gross sales − discount − refunds.
- Cancelled orders have zero recognized revenue.
- Estimated product cost = quantity × unit cost (zero for cancelled orders).
- Estimated contribution = net revenue − estimated product cost.

The order-level refund is treated as the total refund target. Item-level refunds are counted first, and only any remaining difference is allocated across the order's items by gross sales. This avoids double counting when the order refund total already includes line-level refunds. The sample is educational, not a financial ledger.
- Estimated contribution excludes shipping, taxes, payment processing fees, overhead, and recovery value of returned stock.

## Database CRUD
The `Manage Orders (CRUD)` tab provides:
- Create: add an order header
- Read: view orders
- Update: edit an order header
- Delete: remove an order header from SQLite

Database records are stored in `ecommerce.db`. CSV source files remain unchanged by CRUD operations.

## Suggested demo
1. Open Dashboard and explain the KPI cards.
2. Open Reconciled Orders and show the join between order, item, and product-cost data.
3. Open Products and explain net revenue vs estimated contribution.
4. Open Customers & Campaigns and compare segments/campaigns.
5. Open Data Quality and point out the duplicate IDs, invalid status, and orphan item.
6. In Manage Orders, add a sample order, update it, and delete it.
7. Show `outputs/data_quality_exceptions.csv` and the PNG chart files.

## Important limitation
For this small demo, an unknown order status is flagged and set to `Delivered` so the dashboard can demonstrate the workflow. In a production application, unknown statuses should be quarantined for manual review rather than assumed delivered.
