
const API = "/api";

const $ = (id) => document.getElementById(id);

let allOrders = [];

function money(value) {
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2
    }).format(Number(value) || 0);
}

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

async function apiRequest(path, options = {}) {
    const response = await fetch(`${API}${path}`, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    if (!response.ok) {
        let message = `Request failed (${response.status})`;

        try {
            const error = await response.json();
            message = error.detail || message;
        } catch (_) {}

        throw new Error(
            typeof message === "string" ? message : JSON.stringify(message)
        );
    }

    return response.json();
}

function showMessage(id, message, type = "") {
    const element = $(id);
    element.textContent = message;
    element.className = `message ${type}`;
}

async function loadDashboard() {
    try {
        const [orders, analytics] = await Promise.all([
            apiRequest("/orders"),
            apiRequest("/analytics")
        ]);

        allOrders = orders;

        $("connection-status").textContent = "Database connected";
        document.querySelector(".status-dot").style.background = "#20b486";

        const revenue = Number(analytics.revenue) || 0;
        const contribution = Number(analytics.contribution) || 0;
        const totalOrders = Number(analytics.total_orders) || 0;
        const margin = revenue > 0 ? (contribution / revenue) * 100 : 0;

        $("revenue-value").textContent = money(revenue);
        $("contribution-value").textContent = money(contribution);
        $("orders-value").textContent = totalOrders.toLocaleString("en-IN");
        $("margin-value").textContent = `${margin.toFixed(1)}%`;

        renderOrders();
        renderProductChart();
    } catch (error) {
        $("connection-status").textContent = "Connection failed";
        document.querySelector(".status-dot").style.background = "#dc4545";

        $("orders-table").innerHTML = `
            <tr><td colspan="8" class="empty-state">
                Could not load orders. Check that the Python backend is running.
            </td></tr>`;

        showMessage("table-message", error.message, "error");
    }
}

function renderOrders() {
    const query = $("search-orders").value.trim().toLowerCase();

    const filtered = allOrders.filter((order) =>
        [
            order.order_number,
            order.customer,
            order.product,
            order.status
        ].some((value) => String(value).toLowerCase().includes(query))
    );

    if (filtered.length === 0) {
        $("orders-table").innerHTML = `
            <tr><td colspan="8" class="empty-state">
                No orders found. Add a new order to get started.
            </td></tr>`;
        return;
    }

    $("orders-table").innerHTML = filtered.map((order) => {
        const statusClass = order.status === "Pending"
            ? "status-pending"
            : order.status === "Cancelled"
                ? "status-cancelled"
                : "";

        return `
            <tr>
                <td>${escapeHTML(order.order_number)}</td>
                <td>${escapeHTML(order.customer)}</td>
                <td>${escapeHTML(order.product)}</td>
                <td>${Number(order.quantity)}</td>
                <td>${money(order.unit_price)}</td>
                <td>${money(order.unit_cost)}</td>
                <td><span class="status-badge ${statusClass}">
                    ${escapeHTML(order.status)}
                </span></td>
                <td>
                    <div class="action-group">
                        <button class="action-button edit-button"
                            data-action="edit" data-id="${order.id}">
                            Edit
                        </button>
                        <button class="action-button delete-button"
                            data-action="delete" data-id="${order.id}">
                            Delete
                        </button>
                    </div>
                </td>
            </tr>`;
    }).join("");
}

function renderProductChart() {
    const products = {};

    allOrders.forEach((order) => {
        if (order.status !== "Completed") return;

        const name = order.product;
        const revenue = Number(order.quantity) * Number(order.unit_price);
        const contribution = Number(order.quantity) *
            (Number(order.unit_price) - Number(order.unit_cost));

        if (!products[name]) {
            products[name] = { revenue: 0, contribution: 0 };
        }

        products[name].revenue += revenue;
        products[name].contribution += contribution;
    });

    const entries = Object.entries(products)
        .sort((a, b) => b[1].revenue - a[1].revenue)
        .slice(0, 10);

    const chart = $("product-chart");

    if (entries.length === 0) {
        chart.innerHTML = `
            <p class="empty-state">
                No completed orders yet. Add a completed order to see analytics.
            </p>`;
        return;
    }

    const maxRevenue = Math.max(
        1,
        ...entries.map(([, values]) => values.revenue)
    );

    chart.innerHTML = entries.map(([name, values]) => {
        const revenueWidth = Math.max(
            1, values.revenue / maxRevenue * 100
        );

        // Keep negative contributions visible without negative CSS widths.
        const contributionWidth = Math.max(
            1, Math.abs(values.contribution) / maxRevenue * 100
        );

        return `
            <div class="chart-row">
                <div class="chart-product" title="${escapeHTML(name)}">
                    ${escapeHTML(name)}
                </div>
                <div class="bar-stack">
                    <div class="bar bar-revenue"
                        style="width:${revenueWidth}%"
                        title="Revenue: ${money(values.revenue)}"></div>
                    <div class="bar bar-contribution"
                        style="width:${contributionWidth}%"
                        title="Contribution: ${money(values.contribution)}"></div>
                    <small>${money(values.revenue)} revenue ·
                        ${money(values.contribution)} contribution</small>
                </div>
            </div>`;
    }).join("");
}

function openOrderForm(order = null) {
    $("order-form").reset();
    $("form-message").textContent = "";
    $("edit-order-id").value = order ? order.id : "";

    $("modal-title").textContent = order ? "Edit Order" : "Add New Order";
    $("save-order-button").textContent = order ? "Update Order" : "Save Order";

    if (order) {
        $("order-number").value = order.order_number;
        $("customer-name").value = order.customer;
        $("product-name").value = order.product;
        $("quantity").value = order.quantity;
        $("unit-price").value = order.unit_price;
        $("unit-cost").value = order.unit_cost;
        $("order-status").value = order.status;
    } else {
        $("quantity").value = 1;
        $("unit-price").value = 0;
        $("unit-cost").value = 0;
        $("order-status").value = "Completed";
    }

    $("order-modal").hidden = false;
    $("order-number").focus();
}

function closeOrderForm() {
    $("order-modal").hidden = true;
}

function getOrderFormData() {
    return {
        order_number: $("order-number").value.trim(),
        customer: $("customer-name").value.trim(),
        product: $("product-name").value.trim(),
        quantity: Number($("quantity").value),
        unit_price: Number($("unit-price").value),
        unit_cost: Number($("unit-cost").value),
        status: $("order-status").value
    };
}

async function saveOrder(event) {
    event.preventDefault();

    const order = getOrderFormData();

    if (!order.order_number || !order.customer || !order.product) {
        showMessage("form-message", "Please fill in all required fields.", "error");
        return;
    }

    if (
        !Number.isInteger(order.quantity) ||
        order.quantity < 1 ||
        !Number.isFinite(order.unit_price) ||
        order.unit_price < 0 ||
        !Number.isFinite(order.unit_cost) ||
        order.unit_cost < 0
    ) {
        showMessage("form-message", "Enter a valid quantity, price and cost.", "error");
        return;
    }

    const editId = $("edit-order-id").value;
    const button = $("save-order-button");

    button.disabled = true;
    button.textContent = "Saving...";

    try {
        if (editId) {
            await apiRequest(`/orders/${editId}`, {
                method: "PUT",
                body: JSON.stringify(order)
            });
        } else {
            await apiRequest("/orders", {
                method: "POST",
                body: JSON.stringify(order)
            });
        }

        closeOrderForm();
        await loadDashboard();

        showMessage(
            "table-message",
            editId ? "Order updated successfully." : "Order added successfully.",
            "success"
        );
    } catch (error) {
        showMessage("form-message", error.message, "error");
    } finally {
        button.disabled = false;
        button.textContent = editId ? "Update Order" : "Save Order";
    }
}

async function handleOrderAction(event) {
    const button = event.target.closest("button[data-action]");
    if (!button) return;

    const id = Number(button.dataset.id);
    const order = allOrders.find((item) => item.id === id);

    if (!order) {
        showMessage("table-message", "Order not found. Refresh and try again.", "error");
        return;
    }

    if (button.dataset.action === "edit") {
        openOrderForm(order);
        return;
    }

    if (button.dataset.action === "delete") {
        const confirmed = window.confirm(
            `Delete order ${order.order_number}? This cannot be undone.`
        );

        if (!confirmed) return;

        button.disabled = true;

        try {
            await apiRequest(`/orders/${id}`, { method: "DELETE" });
            await loadDashboard();
            showMessage("table-message", "Order deleted successfully.", "success");
        } catch (error) {
            showMessage("table-message", error.message, "error");
        } finally {
            button.disabled = false;
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {
    $("add-order-top").addEventListener("click", () => openOrderForm());
    $("refresh-button").addEventListener("click", loadDashboard);
    $("search-orders").addEventListener("input", renderOrders);
    $("orders-table").addEventListener("click", handleOrderAction);
    $("order-form").addEventListener("submit", saveOrder);

    $("close-modal").addEventListener("click", closeOrderForm);
    $("cancel-modal").addEventListener("click", closeOrderForm);

    $("order-modal").addEventListener("click", (event) => {
        if (event.target === $("order-modal")) closeOrderForm();
    });

    document.querySelectorAll(".nav-link").forEach((link) => {
        link.addEventListener("click", () => {
            document.querySelectorAll(".nav-link").forEach((item) => {
                item.classList.remove("active");
            });
            link.classList.add("active");
        });
    });

    loadDashboard();
});
