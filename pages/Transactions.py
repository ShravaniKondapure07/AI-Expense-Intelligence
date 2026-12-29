
import streamlit as st
import pandas as pd


# ==========================================
# PAGE VALIDATION
# ==========================================

if not st.session_state.get("logged_in", False):
    st.warning("Please login to access your transactions.")
    st.stop()

user = st.session_state.get("user")

if not user:
    st.warning("User information not found. Please login again.")
    st.stop()

user_id = user["user_id"]


# ==========================================
# DATABASE FUNCTION
# ==========================================

from database.db_connection import get_connection


def get_transactions(user_id):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return pd.DataFrame()

        cursor = connection.cursor(dictionary=True)

        query = """
            SELECT
                transaction_id,
                transaction_type,
                amount,
                COALESCE(category, 'Uncategorized') AS category,
                COALESCE(description, '') AS description,
                transaction_date
            FROM transactions
            WHERE user_id = %s
            ORDER BY transaction_date DESC, transaction_id DESC
        """

        cursor.execute(query, (user_id,))
        records = cursor.fetchall()

        return pd.DataFrame(records)

    except Exception as error:
        st.error(f"Unable to load transactions: {error}")
        return pd.DataFrame()

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# ==========================================
# PAGE HEADER
# ==========================================

st.html("""
<div class="dashboard-header">

    <div class="dashboard-eyebrow">
        FINANCIAL ACTIVITY
    </div>

    <h1>Transaction History</h1>

    <p>
        Track, search and manage all your income
        and expenses in one place.
    </p>

</div>
""")


# ==========================================
# LOAD TRANSACTIONS
# ==========================================

df = get_transactions(user_id)

if df.empty:

    st.info(
        "No transactions found. Add your first income "
        "or expense to see your transaction history."
    )

    st.markdown("### Start Tracking Your Money")

    st.write(
        "Your transactions will appear here once you "
        "start recording your income and expenses."
    )

    st.page_link(
        "pages/Add_Transaction.py",
        label="➕ Add Your First Transaction",
        icon="💳"
    )

    st.stop()


# ==========================================
# DATA PREPARATION
# ==========================================

df["amount"] = pd.to_numeric(
    df["amount"],
    errors="coerce"
)

df["transaction_date"] = pd.to_datetime(
    df["transaction_date"],
    errors="coerce"
).dt.date

df["category"] = (
    df["category"].fillna("Uncategorized")
)

df["description"] = (
    df["description"].fillna("")
)

df = df.dropna(
    subset=["amount", "transaction_date"]
).copy()

if df.empty:
    st.info("No valid transaction records are available.")
    st.stop()


# ==========================================
# FILTER SECTION
# ==========================================

st.subheader("Filter Transactions")

filter_col1, filter_col2, filter_col3 = st.columns(
    [1, 1.2, 1.5],
    gap="small"
)

with filter_col1:

    transaction_filter = st.selectbox(
        "Transaction Type",
        ["All", "Income", "Expense"]
    )

with filter_col2:

    categories = sorted(
        df["category"].unique().tolist()
    )

    category_filter = st.selectbox(
        "Category",
        ["All Categories"] + categories
    )

with filter_col3:

    search_text = st.text_input(
        "Search Transactions",
        placeholder="Search category or description..."
    )


# ==========================================
# DATE FILTER
# ==========================================

min_date = min(df["transaction_date"])
max_date = max(df["transaction_date"])

date_range = st.date_input(
    "Select Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)


# ==========================================
# APPLY FILTERS
# ==========================================

filtered_df = df.copy()

if transaction_filter != "All":

    filtered_df = filtered_df[
        filtered_df["transaction_type"] == transaction_filter
    ]

if category_filter != "All Categories":

    filtered_df = filtered_df[
        filtered_df["category"] == category_filter
    ]

if search_text.strip():

    search_mask = (
        filtered_df["description"].str.contains(
            search_text.strip(),
            case=False,
            na=False,
            regex=False
        )
        |
        filtered_df["category"].str.contains(
            search_text.strip(),
            case=False,
            na=False,
            regex=False
        )
    )

    filtered_df = filtered_df[search_mask]

# Handle both one-date and two-date selections
if isinstance(date_range, (tuple, list)):

    if len(date_range) == 2:

        start_date, end_date = date_range

        filtered_df = filtered_df[
            (filtered_df["transaction_date"] >= start_date)
            &
            (filtered_df["transaction_date"] <= end_date)
        ]

    elif len(date_range) == 1:

        selected_date = date_range[0]

        filtered_df = filtered_df[
            filtered_df["transaction_date"] == selected_date
        ]


# ==========================================
# TRANSACTION SUMMARY
# ==========================================

total_income = filtered_df.loc[
    filtered_df["transaction_type"] == "Income",
    "amount"
].sum()

total_expenses = filtered_df.loc[
    filtered_df["transaction_type"] == "Expense",
    "amount"
].sum()

balance = total_income - total_expenses

st.divider()

st.subheader("Transaction Summary")

col1, col2, col3 = st.columns(3, gap="small")

with col1:
    st.metric(
        "💰 Total Income",
        f"₹{total_income:,.2f}"
    )

with col2:
    st.metric(
        "💸 Total Expenses",
        f"₹{total_expenses:,.2f}"
    )

with col3:
    st.metric(
        "✨ Net Balance",
        f"₹{balance:,.2f}"
    )


# ==========================================
# TRANSACTION TABLE
# ==========================================

st.divider()

st.subheader("All Transactions")

st.caption(
    f"Showing {len(filtered_df)} of {len(df)} transactions"
)

if filtered_df.empty:

    st.info(
        "No transactions match the selected filters."
    )

else:

    display_df = filtered_df.copy()

    display_df["transaction_type"] = (
        display_df["transaction_type"].map(
            {
                "Income": "🟢 Income",
                "Expense": "🔴 Expense"
            }
        )
    )

    display_df["amount"] = display_df["amount"].apply(
        lambda amount: f"₹{amount:,.2f}"
    )

    display_df["transaction_date"] = (
        display_df["transaction_date"].apply(
            lambda value: value.strftime("%d %b %Y")
        )
    )

    display_df = display_df.rename(
        columns={
            "transaction_date": "Date",
            "transaction_type": "Type",
            "category": "Category",
            "description": "Description",
            "amount": "Amount"
        }
    )

    display_df = display_df[
        ["Date", "Type", "Category", "Description", "Amount"]
    ]

    st.dataframe(
    display_df,
    use_container_width=True,
    hide_index=True,
    height=350,
    row_height=35
)
# ==========================================
# REFRESH BUTTON
# ==========================================

st.divider()

if st.button(
    "🔄 Refresh Transactions",
    use_container_width=False
):
    st.rerun()


# ==========================================
# FOOTER
# ==========================================

st.caption(
    "✦ Expense Intelligence · Financial Activity"
)
