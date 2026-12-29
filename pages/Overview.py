
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from html import escape


# ==========================================
# PAGE ACCESS
# ==========================================

if not st.session_state.get("logged_in", False):
    st.warning("Please login to access your dashboard.")
    st.stop()

user = st.session_state.get("user")

if not user:
    st.warning("User information not found. Please login again.")
    st.stop()

user_id = user["user_id"]
full_name = escape(str(user.get("full_name", "User")))


# ==========================================
# FETCH DASHBOARD DATA
# ==========================================

def get_dashboard_data(user_id):

    connection = None
    cursor = None

    try:
        from database.db_connection import get_connection

        connection = get_connection()

        if connection is None:
            return None, None, None

        cursor = connection.cursor(dictionary=True)

        current_month = datetime.now().month
        current_year = datetime.now().year

        # Monthly Income and Expenses
        cursor.execute(
            """
            SELECT
                COALESCE(SUM(
                    CASE
                        WHEN transaction_type = 'Income'
                        THEN amount ELSE 0
                    END
                ), 0) AS total_income,

                COALESCE(SUM(
                    CASE
                        WHEN transaction_type = 'Expense'
                        THEN amount ELSE 0
                    END
                ), 0) AS total_expenses

            FROM transactions
            WHERE user_id = %s
            AND MONTH(transaction_date) = %s
            AND YEAR(transaction_date) = %s
            """,
            (user_id, current_month, current_year)
        )

        summary = cursor.fetchone()

        # Recent Transactions
        cursor.execute(
            """
            SELECT
                transaction_type,
                amount,
                category,
                description,
                transaction_date
            FROM transactions
            WHERE user_id = %s
            ORDER BY transaction_date DESC,
                     transaction_id DESC
            LIMIT 4
            """,
            (user_id,)
        )

        recent_transactions = cursor.fetchall()

        # Category-wise Monthly Expenses
        cursor.execute(
            """
            SELECT
                COALESCE(category, 'Uncategorized') AS category,
                SUM(amount) AS total
            FROM transactions
            WHERE user_id = %s
            AND transaction_type = 'Expense'
            AND MONTH(transaction_date) = %s
            AND YEAR(transaction_date) = %s
            GROUP BY COALESCE(category, 'Uncategorized')
            ORDER BY total DESC
            """,
            (user_id, current_month, current_year)
        )

        category_data = cursor.fetchall()

        return summary, recent_transactions, category_data

    except Exception as error:
        st.error(f"Unable to load dashboard data: {error}")
        return None, None, None

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# ==========================================
# LOAD DATA
# ==========================================

summary, recent_transactions, category_data = (
    get_dashboard_data(user_id)
)

if summary is None:
    st.error("Dashboard data could not be loaded.")
    st.stop()


# ==========================================
# FINANCIAL CALCULATIONS
# ==========================================

current_month_name = datetime.now().strftime("%B %Y")

total_income = float(summary["total_income"] or 0)
total_expenses = float(summary["total_expenses"] or 0)

balance = total_income - total_expenses


# ==========================================
# COMPACT DASHBOARD HEADER
# ==========================================

st.html(f"""
<div class="dashboard-header">

    <div class="dashboard-eyebrow">
        ✦ YOUR FINANCIAL OVERVIEW
    </div>

    <h1>Welcome back, {full_name}!</h1>

    <p>
        Track your money. Understand your spending.
        Make smarter financial decisions.
    </p>

</div>
""")

st.caption(f"Monthly Overview · {current_month_name}")


# ==========================================
# FINANCIAL SUMMARY CARDS
# ==========================================

col1, col2, col3 = st.columns(3, gap="small")

with col1:
    st.metric(
        label="💰 Monthly Income",
        value=f"₹{total_income:,.2f}"
    )

with col2:
    st.metric(
        label="💸 Monthly Expenses",
        value=f"₹{total_expenses:,.2f}"
    )

with col3:
    st.metric(
        label="✨ Monthly Balance",
        value=f"₹{balance:,.2f}"
    )


# ==========================================
# MAIN DASHBOARD CONTENT
# ==========================================

left, right = st.columns([1, 1.25], gap="medium")


# ==========================================
# LEFT: DONUT CHART
# ==========================================

with left:

    st.subheader("Expense Breakdown")
    st.caption("Where your money goes")

    if category_data:

        chart_df = pd.DataFrame(category_data)

        chart_df["total"] = pd.to_numeric(
            chart_df["total"],
            errors="coerce"
        ).fillna(0)

        chart_df = chart_df[chart_df["total"] > 0]

        if not chart_df.empty:

            fig = px.pie(
                chart_df,
                names="category",
                values="total",
                hole=0.68,
                color_discrete_sequence=[
                    "#9865ed",
                    "#ff806e",
                    "#b99aff",
                    "#64cfe0",
                    "#e8b86d",
                    "#8cdbb5"
                ]
            )
            fig.update_layout(
    height=310,
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Arial", color="#F8F5FF", size=12),
    margin=dict(t=15, b=75, l=5, r=5),
    legend=dict(
        orientation="h",
        yanchor="top",
        y=-0.20,
        xanchor="center",
        x=0.5,
        font=dict(family="Arial", color="#F8F5FF", size=11),
        title_font=dict(color="#D4C5F7")
    ),
    showlegend=True,
    hoverlabel=dict(
        bgcolor="#302541",
        font_color="#FFFFFF",
        font_size=12
    )
)
            fig.update_traces(
                textposition="inside",
                textinfo="percent",
                hole=0.68,
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "Amount: ₹%{value:,.2f}<br>"
                    "Share: %{percent}"
                    "<extra></extra>"
                )
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
                config={"displayModeBar": False}
            )

        else:
            st.info("No expense records available this month.")

    else:
        st.info(
            "No expenses recorded this month. "
            "Add an expense to view your chart."
        )


# ==========================================
# RIGHT: QUICK SUMMARY
# ==========================================

with right:

    st.subheader("Quick Summary")
    st.caption("Your monthly financial position")

    summary_col1, summary_col2 = st.columns(2)

    with summary_col1:
        st.markdown("**Total Income**")
        st.markdown(f"### ₹{total_income:,.2f}")

    with summary_col2:
        st.markdown("**Total Expenses**")
        st.markdown(f"### ₹{total_expenses:,.2f}")

    st.markdown("**Available Balance**")

    if balance >= 0:
        st.success(f"₹{balance:,.2f}")
    else:
        st.warning(f"₹{balance:,.2f}")

    if total_income > 0:

        expense_percentage = (
            total_expenses / total_income
        ) * 100

        st.caption("Income Spent")

        st.progress(
            min(max(expense_percentage / 100, 0), 1)
        )

        st.caption(
            f"{expense_percentage:.1f}% of recorded income spent"
        )

        if expense_percentage > 100:
            st.warning(
                "Recorded expenses are higher than recorded income."
            )

    else:
        st.caption(
            "Record income to calculate your spending percentage."
        )


# ==========================================
# RECENT TRANSACTIONS
# ==========================================

st.divider()

st.subheader("Recent Transactions")

if recent_transactions:

    transaction_df = pd.DataFrame(recent_transactions)

    transaction_df["amount"] = pd.to_numeric(
        transaction_df["amount"],
        errors="coerce"
    ).fillna(0)

    transaction_df["amount"] = transaction_df["amount"].apply(
        lambda amount: f"₹{amount:,.2f}"
    )

    transaction_df["transaction_date"] = pd.to_datetime(
        transaction_df["transaction_date"],
        errors="coerce"
    ).dt.strftime("%d %b")

    transaction_df["category"] = (
        transaction_df["category"].fillna("Uncategorized")
    )

    transaction_df["description"] = (
        transaction_df["description"].fillna("No description")
    )

    transaction_df = transaction_df.rename(
        columns={
            "transaction_type": "Type",
            "amount": "Amount",
            "category": "Category",
            "description": "Description",
            "transaction_date": "Date"
        }
    )

    st.dataframe(
        transaction_df[
            ["Date", "Type", "Category", "Description", "Amount"]
        ],
        use_container_width=True,
        hide_index=True,
        height=185
    )

else:
    st.info("No transactions found. Add your first transaction.")


# ==========================================
# FOOTER
# ==========================================

st.caption(
    "✦ Expense Intelligence · Smart Finance Management"
)
