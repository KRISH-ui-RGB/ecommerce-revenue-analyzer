# Sample findings

This is a small synthetic dataset created for demonstration.

- Input orders after duplicate order-ID removal: 13
- Cleaned order items after duplicate and orphan removal: 14
- Data-quality exceptions detected: 4
- Gross sales (USD): $767.00
- Discounts (USD): $27.00
- Refunds (USD): $38.00
- Net revenue (USD): $702.00
- Estimated contribution (USD): $336.00

Interpretation:
- Net revenue is lower than gross sales because discounts and refunds are deducted and cancelled orders are excluded.
- Estimated contribution subtracts product cost from net revenue; it is not the same as final accounting profit because shipping, tax, payment fees, overhead, and returned-stock recovery are not included.
- Product and campaign rankings are available in product_summary.csv and campaign_summary.csv.
- Exceptions are listed in data_quality_exceptions.csv for auditability.
