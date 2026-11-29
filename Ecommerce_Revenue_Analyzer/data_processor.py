from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_DIR = Path(__file__).parent / "outputs"
CHART_DIR = OUTPUT_DIR / "charts"
VALID_STATUSES = {"Delivered", "Cancelled", "Partially Refunded", "Refunded"}
VALID_DELIVERY = {"Delivered", "Cancelled", "Delayed", "In Transit", "Returned"}

def load_inputs(data_dir=DATA_DIR):
    orders = pd.read_csv(data_dir / "orders.csv", keep_default_na=False)
    items = pd.read_csv(data_dir / "order_items.csv", keep_default_na=False)
    costs = pd.read_csv(data_dir / "product_costs.csv", keep_default_na=False)
    return orders, items, costs

def _exception(rows, source, record_id, issue, detail):
    rows.append({"source_file": source, "record_id": str(record_id), "issue_type": issue, "details": detail})

def process_data(data_dir=DATA_DIR, output_dir=OUTPUT_DIR):
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "charts").mkdir(parents=True, exist_ok=True)
    orders, items, costs = load_inputs(data_dir)
    exceptions = []

    # Standardize whitespace and empty strings.
    for df in (orders, items, costs):
        for col in df.columns:
            if df[col].dtype == "object":
                df[col] = df[col].astype(str).str.strip()
                df[col] = df[col].replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})

    # Flag duplicate records before keeping the first copy.
    for _, row in orders[orders.duplicated("order_id", keep="first")].iterrows():
        _exception(exceptions, "orders.csv", row.get("order_id"), "Duplicate order ID", "Repeated order_id removed; first record retained.")
    orders = orders.drop_duplicates(subset=["order_id"], keep="first").copy()

    for _, row in items[items.duplicated("item_id", keep="first")].iterrows():
        _exception(exceptions, "order_items.csv", row.get("item_id"), "Duplicate item ID", "Repeated item_id removed; first record retained.")
    items = items.drop_duplicates(subset=["item_id"], keep="first").copy()

    # Required values and numeric validation.
    for _, row in orders[orders["customer_id"].isna() | orders["order_date"].isna()].iterrows():
        _exception(exceptions, "orders.csv", row.get("order_id"), "Missing required value", "Missing customer_id or order_date.")
    orders = orders.dropna(subset=["order_id","order_date","customer_id"]).copy()

    for col in ["order_discount_pct","refund_amount"]:
        orders[col] = pd.to_numeric(orders[col], errors="coerce")
    for _, row in orders[orders["order_discount_pct"].isna() | orders["refund_amount"].isna()].iterrows():
        _exception(exceptions, "orders.csv", row.get("order_id"), "Invalid numeric value", "Discount or refund was not numeric; replaced with 0.")
    orders["order_discount_pct"] = orders["order_discount_pct"].fillna(0).clip(0,100)
    orders["refund_amount"] = orders["refund_amount"].fillna(0).clip(lower=0)

    for idx, row in orders.iterrows():
        if row["order_status"] not in VALID_STATUSES:
            _exception(exceptions, "orders.csv", row["order_id"], "Invalid order status", f"Status '{row['order_status']}' changed to 'Delivered' for demonstration.")
            orders.at[idx, "order_status"] = "Delivered"
        if pd.isna(row["campaign_code"]):
            orders.at[idx, "campaign_code"] = "No Campaign"
        if pd.isna(row["customer_segment"]):
            orders.at[idx, "customer_segment"] = "Unknown"
        if row["delivery_status"] not in VALID_DELIVERY:
            _exception(exceptions, "orders.csv", row["order_id"], "Invalid delivery status", f"Delivery status '{row['delivery_status']}' changed to 'In Transit'.")
            orders.at[idx, "delivery_status"] = "In Transit"

    for col in ["quantity","unit_price","item_refund"]:
        items[col] = pd.to_numeric(items[col], errors="coerce")
    bad_items = items[items["quantity"].isna() | items["unit_price"].isna() | items["item_refund"].isna() |
                      (items["quantity"] <= 0) | (items["unit_price"] < 0) | (items["item_refund"] < 0)]
    for _, row in bad_items.iterrows():
        _exception(exceptions, "order_items.csv", row.get("item_id"), "Invalid item entry", "Invalid quantity, price, or refund; row removed.")
    items = items.drop(index=bad_items.index).copy()
    items = items.dropna(subset=["item_id","order_id","product_id"]).copy()

    # Orphan items are not included in financial totals.
    known_order_ids = set(orders["order_id"])
    orphan_items = items[~items["order_id"].isin(known_order_ids)]
    for _, row in orphan_items.iterrows():
        _exception(exceptions, "order_items.csv", row["item_id"], "Orphan order item", f"Order {row['order_id']} does not exist; row excluded from totals.")
    items = items[items["order_id"].isin(known_order_ids)].copy()

    costs["unit_cost"] = pd.to_numeric(costs["unit_cost"], errors="coerce")
    for _, row in costs[costs["unit_cost"].isna() | (costs["unit_cost"] < 0)].iterrows():
        _exception(exceptions, "product_costs.csv", row.get("product_id"), "Invalid product cost", "Cost missing or negative; row removed.")
    costs = costs.dropna(subset=["product_id","unit_cost"]).copy()
    costs = costs.drop_duplicates(subset=["product_id"], keep="first")

    # Save cleaned source-level datasets.
    orders.to_csv(output_dir/"cleaned_orders.csv", index=False)
    items.to_csv(output_dir/"cleaned_order_items.csv", index=False)
    costs.to_csv(output_dir/"cleaned_product_costs.csv", index=False)

    # Join item-level records to order outcomes and product costs.
    merged = items.merge(orders, on="order_id", how="left", validate="many_to_one")
    merged = merged.merge(costs[["product_id","unit_cost"]], on="product_id", how="left", validate="many_to_one")
    missing_cost = merged[merged["unit_cost"].isna()]
    for _, row in missing_cost.iterrows():
        _exception(exceptions, "product_costs.csv", row["product_id"], "Missing product cost", "No matching cost; cost treated as 0 and flagged.")
    merged["unit_cost"] = merged["unit_cost"].fillna(0)

    merged["gross_sales"] = merged["quantity"] * merged["unit_price"]
    merged["discount_amount"] = merged["gross_sales"] * merged["order_discount_pct"] / 100
    merged["item_refund"] = merged["item_refund"].fillna(0)
    # Treat order-level refund_amount as the order's total refund target. If line-level
    # refunds already explain some/all of it, allocate only the remaining difference.
    item_refund_by_order = merged.groupby("order_id")["item_refund"].transform("sum")
    extra_order_refund = (merged["refund_amount"] - item_refund_by_order).clip(lower=0)
    line_gross_by_order = merged.groupby("order_id")["gross_sales"].transform("sum").replace(0, pd.NA)
    merged["allocated_order_refund"] = (merged["gross_sales"] / line_gross_by_order).fillna(0) * extra_order_refund
    merged["total_refund"] = merged["item_refund"] + merged["allocated_order_refund"]
    merged["net_revenue"] = (merged["gross_sales"] - merged["discount_amount"] - merged["total_refund"]).clip(lower=0)
    # Cancellations have no recognized revenue; refunded orders are reduced by refund values.
    merged.loc[merged["order_status"] == "Cancelled", ["net_revenue","gross_sales","discount_amount","total_refund"]] = 0
    merged["estimated_product_cost"] = merged["quantity"] * merged["unit_cost"]
    merged.loc[merged["order_status"] == "Cancelled", "estimated_product_cost"] = 0
    merged["estimated_contribution"] = merged["net_revenue"] - merged["estimated_product_cost"]
    merged["contribution_margin_pct"] = merged.apply(
        lambda r: (r["estimated_contribution"] / r["net_revenue"] * 100) if r["net_revenue"] else 0, axis=1
    )
    merged["reconciliation_note"] = merged["order_status"].map({
        "Delivered":"Recognized sales after discounts/refunds",
        "Cancelled":"Cancelled order excluded from revenue",
        "Partially Refunded":"Partial refund deducted",
        "Refunded":"Refund deducted; inspect any remaining line-level amount"
    }).fillna("Reviewed")
    merged.to_csv(output_dir/"reconciled_orders.csv", index=False)

    exceptions_df = pd.DataFrame(exceptions, columns=["source_file","record_id","issue_type","details"])
    exceptions_df.to_csv(output_dir/"data_quality_exceptions.csv", index=False)

    # Product, customer segment, and campaign summaries.
    product_summary = merged.groupby(["product_id","product_name"], dropna=False).agg(
        units_sold=("quantity","sum"), gross_sales=("gross_sales","sum"),
        discounts=("discount_amount","sum"), refunds=("total_refund","sum"),
        net_revenue=("net_revenue","sum"), estimated_cost=("estimated_product_cost","sum"),
        estimated_contribution=("estimated_contribution","sum")
    ).reset_index().sort_values("estimated_contribution", ascending=False)
    customer_summary = merged.groupby("customer_segment", dropna=False).agg(
        orders=("order_id","nunique"), net_revenue=("net_revenue","sum"),
        estimated_contribution=("estimated_contribution","sum")
    ).reset_index().sort_values("estimated_contribution", ascending=False)
    campaign_summary = merged.groupby("campaign_code", dropna=False).agg(
        orders=("order_id","nunique"), net_revenue=("net_revenue","sum"),
        discounts=("discount_amount","sum"), refunds=("total_refund","sum"),
        estimated_contribution=("estimated_contribution","sum")
    ).reset_index().sort_values("estimated_contribution", ascending=False)
    product_summary.to_csv(output_dir/"product_summary.csv", index=False)
    customer_summary.to_csv(output_dir/"customer_summary.csv", index=False)
    campaign_summary.to_csv(output_dir/"campaign_summary.csv", index=False)

    # Labelled charts generated as PNG files.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if len(product_summary):
        chart = product_summary.sort_values("net_revenue", ascending=True)
        plt.figure(figsize=(8,4.5))
        plt.barh(chart["product_name"], chart["net_revenue"])
        plt.xlabel("Net Revenue")
        plt.ylabel("Product")
        plt.title("Net Revenue by Product")
        plt.tight_layout()
        plt.savefig(output_dir/"charts"/"net_revenue_by_product.png", dpi=150)
        plt.close()
    if len(campaign_summary):
        chart = campaign_summary.sort_values("estimated_contribution", ascending=True)
        plt.figure(figsize=(8,4.5))
        plt.barh(chart["campaign_code"].fillna("No Campaign"), chart["estimated_contribution"])
        plt.xlabel("Estimated Contribution")
        plt.ylabel("Campaign")
        plt.title("Estimated Contribution by Campaign")
        plt.tight_layout()
        plt.savefig(output_dir/"charts"/"contribution_by_campaign.png", dpi=150)
        plt.close()

    order_summary = merged.groupby(["order_id","order_date","customer_id","customer_segment","campaign_code",
                                    "order_status","delivery_status"], dropna=False).agg(
        gross_sales=("gross_sales","sum"), discounts=("discount_amount","sum"), refunds=("total_refund","sum"),
        net_revenue=("net_revenue","sum"), estimated_product_cost=("estimated_product_cost","sum"),
        estimated_contribution=("estimated_contribution","sum")
    ).reset_index()
    order_summary["reconciliation_note"] = order_summary["order_status"].map({
        "Delivered":"Recognized sales after discounts/refunds",
        "Cancelled":"Cancelled order excluded from revenue",
        "Partially Refunded":"Partial refund deducted",
        "Refunded":"Refund deducted; inspect any remaining line-level amount"
    }).fillna("Reviewed")
    order_summary.to_csv(output_dir/"reconciled_order_summary.csv", index=False)

    return {
        "orders": orders, "items": items, "costs": costs, "merged": merged,
        "order_summary": order_summary, "product_summary": product_summary,
        "customer_summary": customer_summary, "campaign_summary": campaign_summary,
        "exceptions": exceptions_df
    }
