import streamlit as st
import pandas as pd
from pathlib import Path
import matplotlib.pyplot as plt
from data_processor import process_data, DATA_DIR, OUTPUT_DIR
import database

st.set_page_config(page_title="E-Commerce Revenue Analyzer", page_icon="📊", layout="wide")
st.title("📊 E-Commerce Revenue Leakage & Customer Profitability Analyzer")
st.caption("A beginner-friendly demo using sample CSV data, SQLite, Pandas, and Streamlit.")

@st.cache_data
def run_processing():
    return process_data()

try:
    result = run_processing()
except Exception as exc:
    st.error(f"Could not process input data: {exc}")
    st.stop()

database.initialize_database()
# Seed SQLite once from cleaned input data if empty.
db_orders = database.get_orders()
if db_orders.empty:
    database.replace_orders(result["orders"])
db_orders = database.get_orders()

tabs = st.tabs(["Dashboard", "Reconciled Orders", "Products", "Customers & Campaigns", "Data Quality", "Manage Orders (CRUD)", "How to Use"])

with tabs[0]:
    st.subheader("Revenue dashboard")
    orders_df = result["order_summary"]
    total_gross = float(orders_df["gross_sales"].sum())
    total_discounts = float(orders_df["discounts"].sum())
    total_refunds = float(orders_df["refunds"].sum())
    net_revenue = float(orders_df["net_revenue"].sum())
    contribution = float(orders_df["estimated_contribution"].sum())
    cancelled = int((orders_df["order_status"] == "Cancelled").sum())
    c1,c2,c3 = st.columns(3)
    c1.metric("Gross sales", f"${total_gross:,.2f}")
    c2.metric("Discounts", f"${total_discounts:,.2f}")
    c3.metric("Refunds", f"${total_refunds:,.2f}")
    c4,c5,c6 = st.columns(3)
    c4.metric("Net revenue", f"${net_revenue:,.2f}")
    c5.metric("Estimated contribution", f"${contribution:,.2f}")
    c6.metric("Cancelled orders", cancelled)
    st.info("Demo assumptions: currency is USD; order-level refunds are allocated across items by gross sales; product cost is estimated as quantity × unit cost. Shipping, tax, payment fees, and returned-stock recovery are not modeled.")
    chart_path = OUTPUT_DIR/"charts"/"net_revenue_by_product.png"
    if chart_path.exists():
        st.image(str(chart_path), caption="Net revenue by product")
    st.subheader("Top products by estimated contribution")
    st.dataframe(result["product_summary"].head(5), use_container_width=True, hide_index=True)
    st.subheader("Order reconciliation summary")
    st.dataframe(orders_df, use_container_width=True, hide_index=True)

with tabs[1]:
    st.subheader("Reconciled item-level data")
    st.write("Each row represents an order item joined to its order outcome and product cost.")
    st.dataframe(result["merged"], use_container_width=True, hide_index=True)
    st.download_button("Download reconciled item data CSV",
                       result["merged"].to_csv(index=False).encode("utf-8"),
                       "reconciled_orders.csv", "text/csv")
    st.subheader("Order-level reconciliation")
    st.dataframe(result["order_summary"], use_container_width=True, hide_index=True)

with tabs[2]:
    st.subheader("Product profitability")
    st.dataframe(result["product_summary"], use_container_width=True, hide_index=True)
    p = result["product_summary"].sort_values("estimated_contribution", ascending=True)
    fig, ax = plt.subplots(figsize=(8,4))
    ax.barh(p["product_name"], p["estimated_contribution"])
    ax.set_xlabel("Estimated contribution (USD)")
    ax.set_ylabel("Product")
    ax.set_title("Estimated Contribution by Product")
    fig.tight_layout()
    st.pyplot(fig)
    st.download_button("Download product summary", result["product_summary"].to_csv(index=False).encode(), "product_summary.csv", "text/csv")

with tabs[3]:
    left,right = st.columns(2)
    with left:
        st.subheader("Customer segment summary")
        st.dataframe(result["customer_summary"], use_container_width=True, hide_index=True)
    with right:
        st.subheader("Campaign summary")
        st.dataframe(result["campaign_summary"], use_container_width=True, hide_index=True)
        fig, ax = plt.subplots(figsize=(7,4))
        c = result["campaign_summary"].sort_values("estimated_contribution", ascending=True)
        ax.barh(c["campaign_code"].fillna("No Campaign"), c["estimated_contribution"])
        ax.set_xlabel("Estimated contribution (USD)")
        ax.set_ylabel("Campaign")
        ax.set_title("Estimated Contribution by Campaign")
        fig.tight_layout()
        st.pyplot(fig)
    st.download_button("Download customer summary", result["customer_summary"].to_csv(index=False).encode(), "customer_summary.csv", "text/csv")
    st.download_button("Download campaign summary", result["campaign_summary"].to_csv(index=False).encode(), "campaign_summary.csv", "text/csv")

with tabs[4]:
    st.subheader("Data-quality exception report")
    st.write(f"Detected exceptions: **{len(result['exceptions'])}**")
    if result["exceptions"].empty:
        st.success("No data-quality exceptions detected.")
    else:
        st.dataframe(result["exceptions"], use_container_width=True, hide_index=True)
    st.download_button("Download exception report",
                       result["exceptions"].to_csv(index=False).encode("utf-8"),
                       "data_quality_exceptions.csv", "text/csv")
    st.write("Cleaning rules: repeated IDs are reduced to the first row; invalid order statuses are flagged and set to Delivered for this demo; orphan items are excluded; invalid item amounts are removed; missing costs are flagged and treated as zero.")

with tabs[5]:
    st.subheader("SQLite order management (CRUD)")
    st.caption("Create, read, update, and delete order header records in ecommerce.db. Changes here affect the database; rerun processing to refresh the analytical outputs from CSV input.")
    current = database.get_orders()
    st.markdown("#### View records")
    st.dataframe(current, use_container_width=True, hide_index=True)

    st.markdown("#### Add an order")
    with st.form("add_order_form"):
        a,b,c = st.columns(3)
        new_id = a.text_input("Order ID", placeholder="O2001")
        new_date = b.date_input("Order date")
        new_customer = c.text_input("Customer ID", placeholder="C100")
        d,e,f = st.columns(3)
        new_segment = d.selectbox("Customer segment", ["Consumer","Corporate","Home Office","Unknown"])
        new_campaign = e.text_input("Campaign code", value="No Campaign")
        new_status = f.selectbox("Order status", ["Delivered","Cancelled","Partially Refunded","Refunded"])
        g,h,i = st.columns(3)
        new_discount = g.number_input("Discount %", min_value=0.0, max_value=100.0, value=0.0)
        new_refund = h.number_input("Order refund (USD)", min_value=0.0, value=0.0)
        new_delivery = i.selectbox("Delivery status", ["Delivered","Cancelled","Delayed","In Transit","Returned"])
        submitted = st.form_submit_button("Add order")
        if submitted:
            if not new_id.strip() or not new_customer.strip():
                st.error("Order ID and Customer ID are required.")
            else:
                try:
                    database.add_order({"order_id":new_id.strip(),"order_date":str(new_date),
                        "customer_id":new_customer.strip(),"customer_segment":new_segment,
                        "campaign_code":new_campaign.strip() or "No Campaign","order_status":new_status,
                        "order_discount_pct":new_discount,"refund_amount":new_refund,"delivery_status":new_delivery})
                    st.success("Order added to SQLite. Refresh the page to see the updated table.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not add order (order IDs must be unique): {exc}")

    st.markdown("#### Update an order")
    if not current.empty:
        selected = st.selectbox("Choose order to update", current["order_id"].tolist(), key="update_select")
        row = current[current["order_id"] == selected].iloc[0]
        with st.form("update_order_form"):
            x,y,z = st.columns(3)
            u_date = x.text_input("Order date (YYYY-MM-DD)", value=str(row["order_date"]))
            u_customer = y.text_input("Customer ID", value=str(row["customer_id"]))
            segments = ["Consumer","Corporate","Home Office","Unknown"]
            u_segment = z.selectbox("Customer segment", segments, index=segments.index(row["customer_segment"]) if row["customer_segment"] in segments else 0)
            x2,y2,z2 = st.columns(3)
            u_campaign = x2.text_input("Campaign code", value=str(row["campaign_code"] or "No Campaign"))
            statuses = ["Delivered","Cancelled","Partially Refunded","Refunded"]
            u_status = y2.selectbox("Order status", statuses, index=statuses.index(row["order_status"]) if row["order_status"] in statuses else 0)
            u_delivery = z2.selectbox("Delivery status", ["Delivered","Cancelled","Delayed","In Transit","Returned"], index=["Delivered","Cancelled","Delayed","In Transit","Returned"].index(row["delivery_status"]) if row["delivery_status"] in ["Delivered","Cancelled","Delayed","In Transit","Returned"] else 0)
            x3,y3 = st.columns(2)
            u_discount = x3.number_input("Discount %", 0.0, 100.0, float(row["order_discount_pct"]))
            u_refund = y3.number_input("Refund (USD)", 0.0, value=float(row["refund_amount"]))
            if st.form_submit_button("Update selected order"):
                database.update_order(selected, {"order_date":u_date,"customer_id":u_customer,"customer_segment":u_segment,
                    "campaign_code":u_campaign,"order_status":u_status,"order_discount_pct":u_discount,
                    "refund_amount":u_refund,"delivery_status":u_delivery})
                st.success("Order updated in SQLite.")
                st.rerun()

    st.markdown("#### Delete an order")
    if not current.empty:
        delete_id = st.selectbox("Choose order to delete", current["order_id"].tolist(), key="delete_select")
        confirm = st.checkbox("I understand this deletes the selected SQLite order record.")
        if st.button("Delete selected order", disabled=not confirm):
            database.delete_order(delete_id)
            st.success(f"{delete_id} deleted from SQLite.")
            st.rerun()

with tabs[6]:
    st.subheader("How to use this project")
    st.markdown("""
1. Keep the three CSV input files inside the `data` folder.
2. The app cleans the data and writes CSV summaries and PNG charts to `outputs`.
3. The dashboard shows gross sales, discounts, refunds, net revenue, and estimated contribution.
4. Use the Data Quality tab to inspect duplicates, invalid statuses, and orphan items.
5. Use Manage Orders to demonstrate database Create, Read, Update, and Delete operations.
6. The source CSVs are the reproducible analysis inputs. CRUD changes are stored in SQLite and do not silently overwrite the source files.
""")
    st.warning("This is a learning prototype, not an accounting system. Invalid order status is flagged and normalized only to make the sample workflow demonstrable; in real systems, ambiguous statuses should be quarantined for review instead of guessed.")
    st.markdown("#### Files generated")
    for p in sorted(OUTPUT_DIR.rglob("*")):
        if p.is_file():
            st.write(str(p.relative_to(Path(__file__).parent)))
