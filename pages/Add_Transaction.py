
import streamlit as st
from datetime import date

from database.db_connection import get_connection
from modules.notifications import create_notification


# ==========================================
# PART 1: PAGE VALIDATION
# ==========================================

if not st.session_state.get("logged_in", False):
    st.warning("Please login to continue.")
    st.stop()

user = st.session_state.user
user_id = user["user_id"]


# ==========================================
# PART 2: PAGE HEADER
# ==========================================

st.html("""
<div class="dashboard-header">
    <div class="dashboard-eyebrow">MONEY MANAGEMENT</div>
    <h1>Add Transaction</h1>
    <p>
        Record your income and expenses
        to keep your finances organised.
    </p>
</div>
""")


# ==========================================
# PART 3: BUDGET ALERT FUNCTION
# ==========================================

def check_budget_alerts(user_id, category, transaction_date):

    connection = None
    cursor = None
    alerts_created = []

    try:
        connection = get_connection()

        if connection is None:
            return alerts_created

        cursor = connection.cursor()

        month = transaction_date.month
        year = transaction_date.year

        month_name = transaction_date.strftime("%B")

        # Find the budget for this category and month.
        cursor.execute("""
            SELECT budget_amount
            FROM budgets
            WHERE user_id = %s
              AND category = %s
              AND month = %s
              AND year = %s
            LIMIT 1
        """, (user_id, category, month, year))

        budget_record = cursor.fetchone()

        if not budget_record:
            return alerts_created

        budget_amount = float(budget_record[0])

        if budget_amount <= 0:
            return alerts_created

        # Calculate total spending in this category
        # during the selected transaction month.

        month_start = transaction_date.replace(day=1)

        if month == 12:
            next_month = date(year + 1, 1, 1)
        else:
            next_month = date(year, month + 1, 1)

        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = %s
              AND transaction_type = 'Expense'
              AND category = %s
              AND transaction_date >= %s
              AND transaction_date < %s
        """, (
            user_id,
            category,
            month_start,
            next_month
        ))

        total_spending = float(cursor.fetchone()[0])

        cursor.close()
        cursor = None

        connection.close()
        connection = None

        # Check both thresholds independently.
        thresholds = [
    (0.50, "Budget Half Used"),
    (1.00, "Budget Limit Reached")
]

        for threshold, title in thresholds:

            if total_spending < budget_amount * threshold:
                continue

            percentage = round((total_spending / budget_amount) * 100)

            message = (
                f"Your {category} budget for {month_name} {year} "
                f"has reached {percentage}%. "
                f"Spent: ₹{total_spending:,.2f} "
                f"out of ₹{budget_amount:,.2f}."
            )

            # Check whether this exact notification
            # already exists for this user.

            check_connection = get_connection()

            if check_connection is None:
                continue

            check_cursor = check_connection.cursor()

            check_cursor.execute("""
                SELECT notification_id
                FROM notifications
                WHERE user_id = %s
                  AND title = %s
                  AND message = %s
                LIMIT 1
            """, (user_id, title, message))

            existing_notification = check_cursor.fetchone()

            check_cursor.close()
            check_connection.close()

            if existing_notification:
                continue

            create_notification(
                user_id,
                title,
                message,
                "Budget"
            )

            alerts_created.append(title)

        return alerts_created

    except Exception as error:
        print(f"Budget notification error: {error}")
        return alerts_created

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# PART 4: DATABASE INSERT FUNCTION
# ==========================================

def save_transaction(
    user_id,
    transaction_type,
    amount,
    category,
    description,
    transaction_date
):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return False, "Database connection failed."

        cursor = connection.cursor()

        query = """
            INSERT INTO transactions
            (
                user_id,
                transaction_type,
                amount,
                category,
                description,
                transaction_date
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """

        values = (
            user_id,
            transaction_type,
            amount,
            category,
            description,
            transaction_date
        )

        cursor.execute(query, values)
        connection.commit()

        return True, "Transaction saved successfully!"

    except Exception as error:

        if connection:
            connection.rollback()

        return False, f"Unable to save transaction: {error}"

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# PART 5: TRANSACTION TYPE
# ==========================================

st.markdown("### Transaction Details")

transaction_type = st.selectbox(
    "Transaction Type",
    ["Expense", "Income"],
    key="transaction_type_selection"
)


# ==========================================
# PART 6: CATEGORY SELECTION
# ==========================================

if transaction_type == "Expense":

    categories = [
        "Food",
        "Travel",
        "Shopping",
        "Education",
        "Accommodation",
        "Bills & Utilities",
        "Healthcare",
        "Entertainment",
        "Other"
    ]

else:

    categories = [
        "Salary",
        "Allowance",
        "Freelance",
        "Business",
        "Investment",
        "Gift",
        "Other"
    ]


# ==========================================
# PART 7: TRANSACTION FORM
# ==========================================

with st.form("add_transaction_form", clear_on_submit=True):

    category = st.selectbox(
        "Category",
        categories
    )

    amount = st.number_input(
        "Amount (₹)",
        min_value=0.0,
        step=100.0,
        format="%.2f"
    )

    description = st.text_area(
        "Description",
        placeholder="Enter transaction details..."
    )

    transaction_date = st.date_input(
        "Transaction Date",
        value=date.today(),
        max_value=date.today()
    )

    submitted = st.form_submit_button(
        "Save Transaction",
        use_container_width=True
    )


# ==========================================
# PART 8: SAVE TRANSACTION
# ==========================================

if submitted:

    if amount <= 0:

        st.error("Please enter an amount greater than zero.")

    elif not category:

        st.error("Please select a category.")

    else:

        success, message = save_transaction(
            user_id,
            transaction_type,
            amount,
            category,
            description.strip(),
            transaction_date
        )

        if success:

            st.success(message)

            # Budget alerts are only checked for expenses.
            if transaction_type == "Expense":

                alerts = check_budget_alerts(
                    user_id,
                    category,
                    transaction_date
                )

                if alerts:
                    st.info(
                        "Budget alert notification(s) created. "
                        "Check your notification bell."
                    )

            st.page_link(
                "pages/Transactions.py",
                label="View All Transactions",
                icon="📋"
            )

        else:

            st.error(message)


# ==========================================
# PART 9: INFORMATION
# ==========================================

st.markdown("---")

st.markdown("### Why Track Your Transactions?")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("### 💰")
    st.write("Track your income.")

with col2:
    st.markdown("### 📊")
    st.write("Understand your spending.")

with col3:
    st.markdown("### 🎯")
    st.write("Manage your financial goals.")
