
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date
from io import BytesIO
from database.db_connection import get_connection


# =========================================================
# AUTHENTICATION
# =========================================================

user = st.session_state.get("user")

if not user:
    st.warning("Please login to continue.")
    st.stop()

user_id = user["user_id"]


# =========================================================
# PAGE STYLING
# =========================================================

st.html("""
<style>
.report-header {
    background: linear-gradient(115deg, #302541, #49336c, #302541);
    border: 1px solid rgba(212,197,247,0.18);
    border-radius: 15px;
    padding: 13px 19px;
    margin-bottom: 10px;
}
.report-title {
    color: #f8f5ff;
    font-size: 25px;
    font-weight: 750;
    margin: 0;
}
.report-subtitle {
    color: #d4c5f7;
    font-size: 12px;
    margin-top: 4px;
}
.report-card {
    background: linear-gradient(135deg, #302541, #241c32);
    border: 1px solid rgba(212,197,247,0.15);
    border-radius: 12px;
    padding: 11px 13px;
    min-height: 83px;
}
.report-label {
    color: #b9aec9;
    font-size: 11px;
    font-weight: 600;
}
.report-value {
    color: #f8f5ff;
    font-size: 22px;
    font-weight: 750;
    margin-top: 6px;
}
.report-section-title {
    color: #d4c5f7;
    font-size: 17px;
    font-weight: 700;
    margin: 5px 0 8px 0;
}
.report-caption {
    color: #b9aec9;
    font-size: 11px;
}
div[data-testid="stDownloadButton"] button {
    border-radius: 9px;
    font-weight: 600;
}
[data-testid="stMainBlockContainer"] {
    padding-top: 0.8rem;
    padding-bottom: 1rem;
}
div[data-testid="stVerticalBlock"] {
    gap: 0.65rem;
}
</style>
""")

st.html("""
<div class="report-header">
    <div class="report-title">📊 Financial Reports</div>
    <div class="report-subtitle">
        Your complete financial activity in one place.
    </div>
</div>
""")


# =========================================================
# DATABASE FETCH
# =========================================================

@st.cache_data(ttl=15)
def fetch_report_data(uid):

    connection = get_connection()

    if connection is None:
        return None

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # PERSONAL TRANSACTIONS
        cursor.execute("""
            SELECT
                transaction_id,
                transaction_type,
                amount,
                category,
                description,
                transaction_date
            FROM transactions
            WHERE user_id = %s
            ORDER BY transaction_date DESC
        """, (uid,))

        transactions = pd.DataFrame(cursor.fetchall())

        # BUDGETS
        cursor.execute("""
            SELECT
                budget_id,
                category,
                budget_amount,
                month,
                year
            FROM budgets
            WHERE user_id = %s
            ORDER BY year DESC, month DESC
        """, (uid,))

        budgets = pd.DataFrame(cursor.fetchall())

        # SAVINGS GOALS
        cursor.execute("""
            SELECT
                goal_id,
                goal_name,
                target_amount,
                saved_amount,
                target_date
            FROM savings_goals
            WHERE user_id = %s
            ORDER BY goal_id DESC
        """, (uid,))

        savings = pd.DataFrame(cursor.fetchall())

        # GROUP SUMMARY
        # Separate subqueries prevent duplicate expense totals.

        cursor.execute("""
            SELECT
                g.group_id,
                g.group_name,

                (
                    SELECT COUNT(*)
                    FROM group_members gm
                    WHERE gm.group_id = g.group_id
                ) AS member_count,

                (
                    SELECT COALESCE(SUM(ge.amount), 0)
                    FROM group_expenses ge
                    WHERE ge.group_id = g.group_id
                ) AS total_expenses

            FROM expense_groups g
            WHERE g.owner_user_id = %s
            ORDER BY g.group_id DESC
        """, (uid,))

        groups = pd.DataFrame(cursor.fetchall())

        # GROUP EXPENSE DETAILS
        cursor.execute("""
            SELECT
                ge.expense_id,
                ge.group_id,
                g.group_name,
                gm.member_name AS paid_by,
                ge.description,
                ge.amount,
                ge.expense_date

            FROM expense_groups g

            JOIN group_expenses ge
                ON g.group_id = ge.group_id

            JOIN group_members gm
                ON ge.paid_by_member_id = gm.member_id

            WHERE g.owner_user_id = %s

            ORDER BY ge.expense_date DESC
        """, (uid,))

        group_expenses = pd.DataFrame(cursor.fetchall())

        # SUBSCRIPTIONS
        cursor.execute("""
            SELECT
                subscription_id,
                service_name,
                amount,
                billing_cycle,
                next_payment_date
            FROM subscriptions
            WHERE user_id = %s
            ORDER BY next_payment_date
        """, (uid,))

        subscriptions = pd.DataFrame(cursor.fetchall())

        return {
            "transactions": transactions,
            "budgets": budgets,
            "savings": savings,
            "groups": groups,
            "group_expenses": group_expenses,
            "subscriptions": subscriptions
        }

    except Exception as error:
        return {"error": str(error)}

    finally:
        if cursor:
            cursor.close()

        connection.close()


# =========================================================
# LOAD DATA
# =========================================================

data = fetch_report_data(user_id)

if data is None:
    st.error("Unable to connect to the database.")
    st.stop()

if "error" in data:
    st.error(f"Unable to load reports: {data['error']}")
    st.stop()

transactions = data["transactions"]
budgets = data["budgets"]
savings = data["savings"]
groups = data["groups"]
group_expenses = data["group_expenses"]
subscriptions = data["subscriptions"]


# =========================================================
# DATA CLEANING
# =========================================================

transaction_columns = [
    "transaction_id",
    "transaction_type",
    "amount",
    "category",
    "description",
    "transaction_date"
]

for column in transaction_columns:
    if column not in transactions.columns:
        transactions[column] = pd.Series(dtype="object")

transactions["amount"] = pd.to_numeric(
    transactions["amount"],
    errors="coerce"
).fillna(0)

transactions["transaction_date"] = pd.to_datetime(
    transactions["transaction_date"],
    errors="coerce"
)

transactions = transactions.dropna(
    subset=["transaction_date"]
).copy()

transactions["category"] = (
    transactions["category"]
    .fillna("Other")
    .astype(str)
    .str.strip()
    .replace("", "Other")
)

transactions["description"] = (
    transactions["description"]
    .fillna("")
    .astype(str)
)

transactions["transaction_type"] = (
    transactions["transaction_type"]
    .fillna("")
    .astype(str)
)

transactions = transactions[
    transactions["transaction_type"].isin(
        ["Income", "Expense"]
    )
].copy()


# BUDGET CLEANING

if not budgets.empty:

    budgets["budget_amount"] = pd.to_numeric(
        budgets["budget_amount"],
        errors="coerce"
    ).fillna(0)


# SAVINGS CLEANING

if not savings.empty:

    savings["target_amount"] = pd.to_numeric(
        savings["target_amount"],
        errors="coerce"
    ).fillna(0)

    savings["saved_amount"] = pd.to_numeric(
        savings["saved_amount"],
        errors="coerce"
    ).fillna(0)


# GROUP EXPENSE CLEANING

group_expense_columns = [
    "expense_id",
    "group_id",
    "group_name",
    "paid_by",
    "description",
    "amount",
    "expense_date"
]

for column in group_expense_columns:
    if column not in group_expenses.columns:
        group_expenses[column] = pd.Series(dtype="object")

group_expenses["amount"] = pd.to_numeric(
    group_expenses["amount"],
    errors="coerce"
).fillna(0)

group_expenses["expense_date"] = pd.to_datetime(
    group_expenses["expense_date"],
    errors="coerce"
)

group_expenses["group_name"] = (
    group_expenses["group_name"]
    .fillna("Unknown Group")
    .astype(str)
)

group_expenses["paid_by"] = (
    group_expenses["paid_by"]
    .fillna("Unknown")
    .astype(str)
)


# SUBSCRIPTION CLEANING

if not subscriptions.empty:

    subscriptions["amount"] = pd.to_numeric(
        subscriptions["amount"],
        errors="coerce"
    ).fillna(0)


# =========================================================
# DATE FILTERS
# PERSONAL + GROUP EXPENSE DATES
# =========================================================

today = date.today()

available_dates = []

if not transactions.empty:

    available_dates.extend(
        transactions["transaction_date"]
        .dropna()
        .dt.date
        .tolist()
    )

if not group_expenses.empty:

    available_dates.extend(
        group_expenses["expense_date"]
        .dropna()
        .dt.date
        .tolist()
    )

if available_dates:

    minimum_date = min(available_dates)
    maximum_date = max(available_dates)

    default_start = max(
        minimum_date,
        min(today.replace(day=1), maximum_date)
    )

else:

    minimum_date = today.replace(day=1)
    maximum_date = today
    default_start = minimum_date


st.markdown(
    '<div class="report-section-title">📅 Report Filters</div>',
    unsafe_allow_html=True
)

filter1, filter2, filter3 = st.columns([1.5, 1, 0.8])

with filter1:

    date_range = st.date_input(
        "Select Date Range",
        value=(default_start, maximum_date),
        min_value=minimum_date,
        max_value=maximum_date,
        key="reports_date_range"
    )

with filter2:

    transaction_filter = st.selectbox(
        "Transaction Type",
        ["All", "Income", "Expense"],
        key="reports_type_filter"
    )

with filter3:

    st.write("")

    if st.button(
        "↻ Refresh",
        use_container_width=True
    ):
        fetch_report_data.clear()
        st.rerun()


if not isinstance(date_range, (tuple, list)) or len(date_range) != 2:

    st.info("Please select both start and end dates.")
    st.stop()

start_date, end_date = date_range

if start_date > end_date:

    st.error("Start date cannot be after end date.")
    st.stop()


# =========================================================
# FILTER PERSONAL TRANSACTIONS
# =========================================================

filtered_df = transactions[
    (
        transactions["transaction_date"].dt.date >= start_date
    ) &
    (
        transactions["transaction_date"].dt.date <= end_date
    )
].copy()

if transaction_filter != "All":

    filtered_df = filtered_df[
        filtered_df["transaction_type"] == transaction_filter
    ].copy()


# =========================================================
# FILTER GROUP EXPENSES
# =========================================================

selected_group_expenses = group_expenses[
    (
        group_expenses["expense_date"].dt.date >= start_date
    ) &
    (
        group_expenses["expense_date"].dt.date <= end_date
    )
].copy()


# =========================================================
# FINANCIAL SUMMARY
# =========================================================

total_income = filtered_df.loc[
    filtered_df["transaction_type"] == "Income",
    "amount"
].sum()

total_expense = filtered_df.loc[
    filtered_df["transaction_type"] == "Expense",
    "amount"
].sum()

net_balance = total_income - total_expense


def metric_card(label, value, color="#f8f5ff"):

    return f"""
    <div class="report-card">
        <div class="report-label">{label}</div>
        <div class="report-value" style="color:{color}">
            ₹{value:,.2f}
        </div>
    </div>
    """


st.markdown(
    '<div class="report-section-title">💰 Financial Summary</div>',
    unsafe_allow_html=True
)

c1, c2, c3 = st.columns(3)

with c1:

    st.html(
        metric_card(
            "TOTAL INCOME",
            total_income,
            "#7eddb4"
        )
    )

with c2:

    st.html(
        metric_card(
            "PERSONAL EXPENSES",
            total_expense,
            "#ff927f"
        )
    )

with c3:

    balance_color = (
        "#7eddb4"
        if net_balance >= 0
        else "#ff927f"
    )

    st.html(
        metric_card(
            "NET BALANCE",
            net_balance,
            balance_color
        )
    )

st.caption(
    f"Personal transactions: {len(filtered_df)} records | "
    f"{start_date.strftime('%d %b %Y')} – "
    f"{end_date.strftime('%d %b %Y')}"
)


# =========================================================
# CHART CONFIGURATION
# =========================================================

PURPLE = "#9865ed"
LAVENDER = "#b99aff"
CORAL = "#ff806e"
CYAN = "#64cfe0"

CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True
}


def style_chart(fig, height=235):

    fig.update_layout(

        template="plotly_dark",
        height=height,

        margin=dict(
            l=15,
            r=15,
            t=30,
            b=15
        ),

        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",

        font=dict(
            family="Arial",
            color="#F8F5FF",
            size=12
        ),

        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(
                color="#F8F5FF",
                size=11
            ),
            title_font=dict(
                color="#D4C5F7",
                size=11
            )
        ),

        xaxis=dict(
            title_font=dict(
                color="#D4C5F7",
                size=12
            ),
            tickfont=dict(
                color="#F8F5FF",
                size=11
            ),
            showgrid=False,
            zeroline=False
        ),

        yaxis=dict(
            title_font=dict(
                color="#D4C5F7",
                size=12
            ),
            tickfont=dict(
                color="#F8F5FF",
                size=11
            ),
            gridcolor="rgba(212,197,247,0.15)",
            zeroline=False
        ),

        hoverlabel=dict(
            bgcolor="#302541",
            font_color="#FFFFFF",
            font_size=12
        )
    )

    return fig


# =========================================================
# FINANCIAL ANALYSIS
# =========================================================

st.markdown(
    '<div class="report-section-title">📈 Financial Analysis</div>',
    unsafe_allow_html=True
)

chart_left, chart_right = st.columns(2, gap="medium")

expense_df = filtered_df[
    filtered_df["transaction_type"] == "Expense"
].copy()


# SPENDING BY CATEGORY

with chart_left:

    st.markdown("**Spending by Category**")

    if not expense_df.empty:

        category_report = (
            expense_df
            .groupby("category", as_index=False)["amount"]
            .sum()
            .sort_values("amount", ascending=False)
        )

        fig = px.pie(
            category_report,
            names="category",
            values="amount",
            hole=0.65,
            color_discrete_sequence=[
                PURPLE,
                CORAL,
                CYAN,
                LAVENDER,
                "#e6b566",
                "#65b8a5"
            ]
        )

        fig.update_traces(
            textposition="inside",
            textinfo="percent",
            hovertemplate=(
                "<b>%{label}</b><br>"
                "₹%{value:,.2f}<extra></extra>"
            )
        )

        fig.add_annotation(
            text=f"₹{total_expense:,.0f}",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(
                size=19,
                color="#f8f5ff"
            )
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True,
            config=CHART_CONFIG
        )

        top = category_report.iloc[0]

        st.caption(
            f"Highest category: {top['category']} — "
            f"₹{top['amount']:,.2f}"
        )

    else:

        st.info("No expenses in the selected period.")


# MONTHLY INCOME VS EXPENSES

with chart_right:

    st.markdown("**Monthly Income vs Expenses**")

    monthly_source = filtered_df.copy()

    if not monthly_source.empty:

        monthly_source["Month"] = (
            monthly_source["transaction_date"].dt.to_period("M")
        )

        monthly_report = monthly_source.pivot_table(
            index="Month",
            columns="transaction_type",
            values="amount",
            aggfunc="sum",
            fill_value=0
        )

        for col in ["Income", "Expense"]:

            if col not in monthly_report.columns:
                monthly_report[col] = 0

        monthly_report = monthly_report[
            ["Income", "Expense"]
        ].sort_index()

        monthly_chart = monthly_report.reset_index()

        monthly_chart["Month"] = (
            monthly_chart["Month"].dt.strftime("%b %Y")
        )

        monthly_long = monthly_chart.melt(
            id_vars="Month",
            value_vars=["Income", "Expense"],
            var_name="Type",
            value_name="Amount"
        )

        fig_monthly = px.bar(
            monthly_long,
            x="Month",
            y="Amount",
            color="Type",
            barmode="group",
            color_discrete_map={
                "Income": CYAN,
                "Expense": CORAL
            }
        )

        fig_monthly.update_xaxes(showgrid=False)

        fig_monthly.update_yaxes(
            gridcolor="rgba(212,197,247,0.10)"
        )

        st.plotly_chart(
            style_chart(fig_monthly),
            use_container_width=True,
            config=CHART_CONFIG
        )

    else:

        monthly_chart = pd.DataFrame(
            columns=["Month", "Income", "Expense"]
        )

        st.info("No monthly transaction data available.")


# =========================================================
# BUDGET REPORT
# =========================================================

st.divider()

st.markdown(
    '<div class="report-section-title">🎯 Budget Overview</div>',
    unsafe_allow_html=True
)

budget_report = pd.DataFrame()

if not budgets.empty:

    start_period = start_date.year * 12 + start_date.month
    end_period = end_date.year * 12 + end_date.month

    budget_report = budgets.copy()

    budget_report["period"] = (
        budget_report["year"].astype(int) * 12 +
        budget_report["month"].astype(int)
    )

    budget_report = budget_report[
        (budget_report["period"] >= start_period) &
        (budget_report["period"] <= end_period)
    ].copy()

    if not budget_report.empty:

        spent_values = []

        for _, budget in budget_report.iterrows():

            matching = transactions[
                (transactions["transaction_type"] == "Expense") &
                (
                    transactions["category"].str.lower() ==
                    str(budget["category"]).strip().lower()
                ) &
                (
                    transactions["transaction_date"].dt.month ==
                    int(budget["month"])
                ) &
                (
                    transactions["transaction_date"].dt.year ==
                    int(budget["year"])
                )
            ]

            spent_values.append(
                matching["amount"].sum()
            )

        budget_report["Spent"] = spent_values

        budget_report["Remaining"] = (
            budget_report["budget_amount"] -
            budget_report["Spent"]
        )

        budget_total = budget_report["budget_amount"].sum()
        budget_spent = budget_report["Spent"].sum()
        budget_remaining = budget_total - budget_spent

        b1, b2, b3 = st.columns(3)

        with b1:

            st.metric(
                "Total Budget",
                f"₹{budget_total:,.2f}"
            )

        with b2:

            st.metric(
                "Budget Used",
                f"₹{budget_spent:,.2f}"
            )

        with b3:

            st.metric(
                "Remaining",
                f"₹{budget_remaining:,.2f}"
            )

        budget_display = budget_report[
            [
                "category",
                "budget_amount",
                "Spent",
                "Remaining"
            ]
        ].rename(columns={
            "category": "Category",
            "budget_amount": "Budget (₹)",
            "Spent": "Spent (₹)",
            "Remaining": "Remaining (₹)"
        })

        st.dataframe(
            budget_display,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No budgets found for the selected reporting period."
        )

else:

    st.info("No budgets have been created yet.")


# =========================================================
# SAVINGS GOALS REPORT
# =========================================================

st.divider()

st.markdown(
    '<div class="report-section-title">💎 Savings Goals</div>',
    unsafe_allow_html=True
)

if not savings.empty:

    total_target = savings["target_amount"].sum()
    total_saved = savings["saved_amount"].sum()

    progress = (
        (total_saved / total_target * 100)
        if total_target > 0
        else 0
    )

    s1, s2, s3 = st.columns(3)

    with s1:

        st.metric(
            "Total Target",
            f"₹{total_target:,.2f}"
        )

    with s2:

        st.metric(
            "Total Saved",
            f"₹{total_saved:,.2f}"
        )

    with s3:

        st.metric(
            "Overall Progress",
            f"{progress:.1f}%"
        )

    st.markdown("**Individual Goal Progress**")

    for _, goal in savings.iterrows():

        goal_name = str(goal["goal_name"])
        target = float(goal["target_amount"])
        saved = float(goal["saved_amount"])

        goal_progress = (
            (saved / target * 100)
            if target > 0
            else 0
        )

        visual_progress = max(
            0,
            min(100, goal_progress)
        )

        st.markdown(f"**{goal_name}**")

        progress_col, percentage_col = st.columns([5, 1])

        with progress_col:

            st.progress(
                int(round(visual_progress))
            )

        with percentage_col:

            st.markdown(
                f"**{goal_progress:.1f}%**"
            )

        st.caption(
            f"₹{saved:,.2f} saved out of "
            f"₹{target:,.2f} target"
            + (
                f" | Target date: {goal['target_date']}"
                if pd.notna(goal["target_date"])
                else ""
            )
        )

else:

    st.info("No savings goals have been created yet.")


# =========================================================
# GROUP EXPENSE REPORT
# =========================================================

st.divider()

st.markdown(
    '<div class="report-section-title">👥 Group Expenses</div>',
    unsafe_allow_html=True
)

# Total of group expenses within the selected date range.
group_total = selected_group_expenses["amount"].sum()

# Number of shared expense records.
group_record_count = len(selected_group_expenses)

# Number of groups with expenses in the selected period.
group_count = selected_group_expenses["group_id"].nunique()


g1, g2, g3 = st.columns(3)

with g1:

    st.metric(
        "Shared Expenses",
        f"₹{group_total:,.2f}"
    )

with g2:

    st.metric(
        "Shared Expense Records",
        group_record_count
    )

with g3:

    st.metric(
        "Groups With Expenses",
        group_count
    )


if not selected_group_expenses.empty:

    # GROUP-WISE SUMMARY

    group_summary = (
        selected_group_expenses
        .groupby("group_name", as_index=False)["amount"]
        .sum()
        .rename(columns={
            "group_name": "Group",
            "amount": "Total Expenses (₹)"
        })
    )

    st.markdown("**Group-wise Expense Summary**")

    st.dataframe(
        group_summary,
        use_container_width=True,
        hide_index=True
    )

    # MEMBER-WISE CONTRIBUTIONS

    member_summary = (
        selected_group_expenses
        .groupby(
            ["group_name", "paid_by"],
            as_index=False
        )["amount"]
        .sum()
        .rename(columns={
            "group_name": "Group",
            "paid_by": "Paid By",
            "amount": "Contribution (₹)"
        })
    )

    st.markdown("**Member Contributions**")

    st.dataframe(
        member_summary,
        use_container_width=True,
        hide_index=True
    )

    # EXPENSE DETAILS

    group_detail = selected_group_expenses[
        [
            "expense_date",
            "group_name",
            "paid_by",
            "description",
            "amount"
        ]
    ].copy()

    group_detail["expense_date"] = (
        group_detail["expense_date"].dt.strftime("%d-%m-%Y")
    )

    group_detail.columns = [
        "Date",
        "Group",
        "Paid By",
        "Description",
        "Amount (₹)"
    ]

    with st.expander("View Group Expense Details"):

        st.dataframe(
            group_detail,
            use_container_width=True,
            hide_index=True
        )

else:

    st.info(
        "No group expenses found in the selected date range. "
        "Try selecting a wider date range."
    )


st.caption(
    "Group expenses are reported separately from personal "
    "transactions. They are not included in your personal "
    "income, personal expenses or net balance."
)


# =========================================================
# SUBSCRIPTION REPORT
# =========================================================

st.divider()

st.markdown(
    '<div class="report-section-title">🔄 Subscriptions</div>',
    unsafe_allow_html=True
)

if not subscriptions.empty:

    subscription_total = subscriptions["amount"].sum()

    sub1, sub2 = st.columns(2)

    with sub1:

        st.metric(
            "Total Subscription Amounts",
            f"₹{subscription_total:,.2f}"
        )

    with sub2:

        st.metric(
            "Active Subscription Records",
            len(subscriptions)
        )

    subscription_display = subscriptions[
        [
            "service_name",
            "amount",
            "billing_cycle",
            "next_payment_date"
        ]
    ].copy()

    subscription_display.columns = [
        "Service",
        "Amount (₹)",
        "Billing Cycle",
        "Next Payment"
    ]

    st.dataframe(
        subscription_display,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Subscription amounts are shown as recorded. "
        "They are not added to personal transaction expenses."
    )

else:

    st.info("No subscriptions have been recorded yet.")


# =========================================================
# TRANSACTION DETAILS
# =========================================================

st.divider()

st.markdown(
    '<div class="report-section-title">🧾 Transaction Details</div>',
    unsafe_allow_html=True
)

if not filtered_df.empty:

    transaction_display = filtered_df[
        [
            "transaction_id",
            "transaction_date",
            "transaction_type",
            "category",
            "description",
            "amount"
        ]
    ].copy()

    transaction_display["transaction_date"] = (
        transaction_display["transaction_date"]
        .dt.strftime("%d-%m-%Y")
    )

    transaction_display.columns = [
        "ID",
        "Date",
        "Type",
        "Category",
        "Description",
        "Amount (₹)"
    ]

    st.dataframe(
        transaction_display,
        use_container_width=True,
        hide_index=True,
        height=190
    )

    st.caption(
        f"Showing {len(transaction_display)} "
        f"personal transaction records."
    )

else:

    st.info(
        "No personal transactions found for the selected period."
    )


# =========================================================
# DOWNLOAD REPORTS
# =========================================================

st.divider()

st.markdown(
    '<div class="report-section-title">⬇️ Download Financial Reports</div>',
    unsafe_allow_html=True
)

export_df = filtered_df[
    [
        "transaction_id",
        "transaction_date",
        "transaction_type",
        "category",
        "description",
        "amount"
    ]
].copy()

export_df.columns = [
    "Transaction ID",
    "Date",
    "Transaction Type",
    "Category",
    "Description",
    "Amount (₹)"
]

if not export_df.empty:

    export_df["Date"] = pd.to_datetime(
        export_df["Date"]
    ).dt.strftime("%Y-%m-%d")


csv_file = export_df.to_csv(
    index=False
).encode("utf-8-sig")


# =========================================================
# EXCEL EXPORT
# =========================================================

excel_file = None
excel_error = None

try:

    buffer = BytesIO()

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl"
    ) as writer:

        export_df.to_excel(
            writer,
            sheet_name="Transactions",
            index=False
        )

        if not monthly_chart.empty:

            monthly_chart.to_excel(
                writer,
                sheet_name="Monthly Summary",
                index=False
            )

        if not budget_report.empty:

            budget_report.to_excel(
                writer,
                sheet_name="Budgets",
                index=False
            )

        if not savings.empty:

            savings.to_excel(
                writer,
                sheet_name="Savings Goals",
                index=False
            )

        if not groups.empty:

            groups.to_excel(
                writer,
                sheet_name="Groups",
                index=False
            )

        if not group_expenses.empty:

            group_expenses.to_excel(
                writer,
                sheet_name="Group Expenses",
                index=False
            )

        if not group_summary.empty if not selected_group_expenses.empty else False:

            group_summary.to_excel(
                writer,
                sheet_name="Group Summary",
                index=False
            )

        if not member_summary.empty if not selected_group_expenses.empty else False:

            member_summary.to_excel(
                writer,
                sheet_name="Member Contributions",
                index=False
            )

        if not subscriptions.empty:

            subscriptions.to_excel(
                writer,
                sheet_name="Subscriptions",
                index=False
            )

    excel_file = buffer.getvalue()

except Exception as error:

    excel_error = str(error)


# =========================================================
# PDF EXPORT
# =========================================================

pdf_file = None
pdf_error = None

try:

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle
    )

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=10 * mm,
        leftMargin=10 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm
    )

    styles = getSampleStyleSheet()

    story = []

    story.append(
        Paragraph(
            "Expense Intelligence - Financial Report",
            styles["Title"]
        )
    )

    story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            f"Report Period: "
            f"{start_date.strftime('%d %b %Y')} "
            f"to {end_date.strftime('%d %b %Y')}",
            styles["Normal"]
        )
    )

    story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            f"Personal Income: Rs. {total_income:,.2f} | "
            f"Personal Expenses: Rs. {total_expense:,.2f} | "
            f"Net Balance: Rs. {net_balance:,.2f}",
            styles["Normal"]
        )
    )

    story.append(
        Paragraph(
            f"Group Expenses: Rs. {group_total:,.2f}",
            styles["Normal"]
        )
    )

    story.append(Spacer(1, 12))

    def add_pdf_table(title, dataframe):

        if dataframe.empty:
            return

        story.append(
            Paragraph(
                title,
                styles["Heading2"]
            )
        )

        pdf_rows = [
            [str(column) for column in dataframe.columns]
        ]

        for row in dataframe.head(100).itertuples(index=False):

            pdf_rows.append([
                str(value)[:45]
                for value in row
            ])

        table = Table(
            pdf_rows,
            repeatRows=1
        )

        table.setStyle(
            TableStyle([
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#49336c")
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.4,
                    colors.HexColor("#c9c0d8")
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    7
                ),
                (
                    "PADDING",
                    (0, 0),
                    (-1, -1),
                    5
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE"
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#f2eef8")
                    ]
                )
            ])
        )

        story.append(table)
        story.append(Spacer(1, 10))


    # PERSONAL TRANSACTIONS

    add_pdf_table(
        "Personal Transactions",
        export_df
    )

    # BUDGET REPORT

    if not budget_report.empty:

        add_pdf_table(
            "Budget Report",
            budget_report[
                [
                    "category",
                    "budget_amount",
                    "Spent",
                    "Remaining"
                ]
            ]
        )

    # SAVINGS

    if not savings.empty:

        add_pdf_table(
            "Savings Goals",
            savings
        )

    # GROUP SUMMARY

    if not groups.empty:

        add_pdf_table(
            "Group Summary",
            groups
        )

    # GROUP EXPENSES

    if not selected_group_expenses.empty:

        add_pdf_table(
            "Group Expenses",
            group_detail
        )

        add_pdf_table(
            "Group-wise Summary",
            group_summary
        )

        add_pdf_table(
            "Member Contributions",
            member_summary
        )

    # SUBSCRIPTIONS

    if not subscriptions.empty:

        add_pdf_table(
            "Subscriptions",
            subscriptions
        )

    document.build(story)

    pdf_file = buffer.getvalue()

except Exception as error:

    pdf_error = str(error)


# =========================================================
# DOWNLOAD BUTTONS
# =========================================================

d1, d2, d3 = st.columns(3)

with d1:

    st.download_button(
        "📥 CSV",
        data=csv_file,
        file_name="expense_intelligence_transactions.csv",
        mime="text/csv",
        use_container_width=True
    )

with d2:

    if excel_file:

        st.download_button(
            "📊 Excel",
            data=excel_file,
            file_name="expense_intelligence_full_report.xlsx",
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            use_container_width=True
        )

    else:

        st.warning("Excel export unavailable.")

        if excel_error:
            st.caption(excel_error)


with d3:

    if pdf_file:

        st.download_button(
            "📄 PDF",
            data=pdf_file,
            file_name="expense_intelligence_full_report.pdf",
            mime="application/pdf",
            use_container_width=True
        )

    else:

        st.warning("PDF export unavailable.")

        if pdf_error:
            st.caption(pdf_error)


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.caption(
    "Expense Intelligence | Complete Personal and Group Financial Reporting"
)
