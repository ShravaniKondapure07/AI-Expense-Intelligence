
import streamlit as st
import pandas as pd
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
    <div class="dashboard-eyebrow">
        FINANCIAL PLANNING
    </div>
    <h1>Budget & Savings</h1>
    <p>
        Plan your monthly budget, monitor spending
        and build your savings goals.
    </p>
</div>
""")


# ==========================================
# PART 3: DATABASE FUNCTIONS
# ==========================================

def get_connection_data(query, values):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return []

        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, values)

        return cursor.fetchall()

    except Exception as error:
        st.error(f"Database Error: {error}")
        return []

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


def save_budget(user_id, category, amount, month, year):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return False, "Database connection failed."

        cursor = connection.cursor()

        query = """
            SELECT budget_id
            FROM budgets
            WHERE user_id = %s
            AND category = %s
            AND month = %s
            AND year = %s
        """

        cursor.execute(
            query,
            (user_id, category, month, year)
        )

        existing = cursor.fetchone()

        if existing:

            cursor.execute(
                """
                UPDATE budgets
                SET budget_amount = %s
                WHERE budget_id = %s
                """,
                (amount, existing[0])
            )

        else:

            cursor.execute(
                """
                INSERT INTO budgets
                (user_id, category, budget_amount, month, year)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, category, amount, month, year)
            )

        connection.commit()

        return True, "Budget saved successfully!"

    except Exception as error:

        if connection:
            connection.rollback()

        return False, f"Unable to save budget: {error}"

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


def add_savings(user_id, goal_id, amount):

    connection = None
    cursor = None

    try:
        connection = get_connection()

        if connection is None:
            return False, "Database connection failed.", False, 0

        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT goal_name, target_amount, saved_amount
            FROM savings_goals
            WHERE goal_id = %s AND user_id = %s
            FOR UPDATE
            """,
            (goal_id, user_id)
        )

        goal = cursor.fetchone()

        if not goal:
            connection.rollback()
            return False, "Savings goal not found.", False, 0

        goal_name = goal["goal_name"]
        target = float(goal["target_amount"])
        saved = float(goal["saved_amount"])
        remaining = target - saved

        if remaining <= 0:
            connection.rollback()
            return False, "This savings goal is already completed.", False, saved

        if amount <= 0:
            connection.rollback()
            return False, "Please enter an amount greater than zero.", False, saved

        if amount > remaining:
            connection.rollback()
            return False, (
                f"You can add a maximum of ₹{remaining:,.2f} "
                "to this goal."
            ), False, saved

        new_saved_amount = saved + amount
        completed = new_saved_amount >= target

        cursor.execute(
            """
            UPDATE savings_goals
            SET saved_amount = %s
            WHERE goal_id = %s AND user_id = %s
            """,
            (new_saved_amount, goal_id, user_id)
        )

        connection.commit()

        if completed:
            message = (
                f"Congratulations! Your goal is completed. "
                f"Total saved: ₹{new_saved_amount:,.2f}"
            )
        else:
            message = (
                f"₹{amount:,.2f} added successfully! "
                f"Your new saved amount is ₹{new_saved_amount:,.2f}."
            )

        return True, message, completed, new_saved_amount

    except Exception as error:

        if connection:
            connection.rollback()

        return False, f"Unable to add savings: {error}", False, 0

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# PART 4: MONTH SELECTION
# ==========================================

today = date.today()

month_names = [
    "January", "February", "March", "April",
    "May", "June", "July", "August",
    "September", "October", "November", "December"
]

col1, col2 = st.columns(2)

with col1:
    selected_month = st.selectbox(
        "Select Month",
        range(1, 13),
        index=today.month - 1,
        format_func=lambda x: month_names[x - 1]
    )

with col2:
    selected_year = st.number_input(
        "Select Year",
        min_value=2020,
        max_value=2100,
        value=today.year,
        step=1
    )


# ==========================================
# PART 5: ADD OR UPDATE BUDGET
# ==========================================

st.markdown("---")
st.markdown("### Set Your Monthly Budget")

expense_categories = [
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

with st.form("budget_form"):

    budget_category = st.selectbox(
        "Expense Category",
        expense_categories
    )

    budget_amount = st.number_input(
        "Monthly Budget Amount (₹)",
        min_value=0.0,
        step=500.0,
        format="%.2f"
    )

    budget_submitted = st.form_submit_button(
        "Save Budget",
        use_container_width=True
    )


if budget_submitted:

    if budget_amount <= 0:
        st.error("Please enter a budget greater than zero.")

    else:

        success, message = save_budget(
            user_id,
            budget_category,
            budget_amount,
            selected_month,
            int(selected_year)
        )

        if success:
            st.success(message)
            st.rerun()

        else:
            st.error(message)


# ==========================================
# PART 6: FETCH BUDGETS
# ==========================================

budget_query = """
    SELECT
        budget_id,
        category,
        budget_amount
    FROM budgets
    WHERE user_id = %s
    AND month = %s
    AND year = %s
    ORDER BY category
"""

budgets = get_connection_data(
    budget_query,
    (user_id, selected_month, int(selected_year))
)


# ==========================================
# PART 7: FETCH EXPENSES
# ==========================================

expense_query = """
    SELECT
        category,
        SUM(amount) AS total_spent
    FROM transactions
    WHERE user_id = %s
    AND transaction_type = 'Expense'
    AND MONTH(transaction_date) = %s
    AND YEAR(transaction_date) = %s
    GROUP BY category
"""

expenses = get_connection_data(
    expense_query,
    (user_id, selected_month, int(selected_year))
)


# ==========================================
# PART 8: BUDGET OVERVIEW
# ==========================================

st.markdown("---")
st.markdown("### Your Budget Overview")

budget_df = pd.DataFrame(budgets)
expense_df = pd.DataFrame(expenses)

if not budget_df.empty:

    if expense_df.empty:
        expense_df = pd.DataFrame(
            columns=["category", "total_spent"]
        )

    budget_df["budget_amount"] = pd.to_numeric(
        budget_df["budget_amount"]
    )

    if not expense_df.empty:
        expense_df["total_spent"] = pd.to_numeric(
            expense_df["total_spent"]
        )

    overview = budget_df.merge(
        expense_df,
        on="category",
        how="left"
    )

    overview["total_spent"] = (
        overview["total_spent"].fillna(0)
    )

    overview["remaining"] = (
        overview["budget_amount"] -
        overview["total_spent"]
    )

    total_budget = overview["budget_amount"].sum()
    total_spent = overview["total_spent"].sum()
    remaining = total_budget - total_spent

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Budget", f"₹{total_budget:,.2f}")
    col2.metric("Total Spent", f"₹{total_spent:,.2f}")
    col3.metric("Remaining Budget", f"₹{remaining:,.2f}")

    st.markdown("---")
    st.markdown("### Category-wise Budget")

    for _, row in overview.iterrows():

        st.markdown(f"**{row['category']}**")

        budget = float(row["budget_amount"])
        spent = float(row["total_spent"])
        remaining_amount = float(row["remaining"])

        progress = min(spent / budget, 1.0) if budget > 0 else 0

        st.progress(progress)

        c1, c2, c3 = st.columns(3)

        c1.write(f"Budget: ₹{budget:,.2f}")
        c2.write(f"Spent: ₹{spent:,.2f}")
        c3.write(f"Remaining: ₹{remaining_amount:,.2f}")

        if spent > budget:
            st.warning(
                f"You exceeded your {row['category']} budget."
            )

        st.write("")

else:

    st.info(
        "No budgets set for this month. "
        "Create your first category budget above."
    )


# ==========================================
# PART 9: CREATE SAVINGS GOAL
# ==========================================

st.markdown("---")
st.markdown("### Savings Goals")

st.write(
    "Create a savings goal and track how much "
    "you have saved towards it."
)

with st.form("savings_goal_form"):

    goal_name = st.text_input(
        "Goal Name",
        placeholder="Example: Emergency Fund"
    )

    target_amount = st.number_input(
        "Target Amount (₹)",
        min_value=0.0,
        step=500.0
    )

    initial_saved = st.number_input(
        "Already Saved (₹)",
        min_value=0.0,
        step=100.0
    )

    target_date = st.date_input(
        "Target Date",
        value=date.today()
    )

    goal_submitted = st.form_submit_button(
        "Create Savings Goal",
        use_container_width=True
    )


if goal_submitted:

    if not goal_name.strip():
        st.error("Please enter a goal name.")

    elif target_amount <= 0:
        st.error("Target amount must be greater than zero.")

    elif initial_saved > target_amount:
        st.error("Saved amount cannot exceed the target amount.")

    elif target_date < date.today():
        st.error("Please select today or a future target date.")

    else:

        connection = None
        cursor = None

        try:

            connection = get_connection()

            if connection is None:
                st.error("Database connection failed.")

            else:

                cursor = connection.cursor()

                cursor.execute(
                    """
                    INSERT INTO savings_goals
                    (
                        user_id,
                        goal_name,
                        target_amount,
                        saved_amount,
                        target_date
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        goal_name.strip(),
                        target_amount,
                        initial_saved,
                        target_date
                    )
                )

                connection.commit()

                st.success("Savings goal created successfully!")
                st.rerun()

        except Exception as error:

            if connection:
                connection.rollback()

            st.error(f"Unable to create goal: {error}")

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()


# ==========================================
# PART 10: DISPLAY AND UPDATE SAVINGS GOALS
# ==========================================

goals_query = """
    SELECT
        goal_id,
        goal_name,
        target_amount,
        saved_amount,
        target_date
    FROM savings_goals
    WHERE user_id = %s
    AND saved_amount < target_amount
    ORDER BY target_date
"""

goals = get_connection_data(
    goals_query,
    (user_id,)
)

if goals:

    st.markdown("### Your Active Goals")

    for goal in goals:

        goal_id = goal["goal_id"]
        goal_name = goal["goal_name"]
        target = float(goal["target_amount"])
        saved = float(goal["saved_amount"])

        remaining = max(target - saved, 0)

        progress = (
            min(saved / target, 1.0)
            if target > 0 else 0
        )

        progress_percentage = progress * 100

        st.markdown(f"**🎯 {goal_name}**")

        st.progress(progress)

        col1, col2, col3 = st.columns(3)

        col1.metric("Saved Amount", f"₹{saved:,.2f}")
        col2.metric("Target Amount", f"₹{target:,.2f}")
        col3.metric("Remaining Amount", f"₹{remaining:,.2f}")

        st.caption(
            f"Goal Progress: {progress_percentage:.1f}%"
        )

        st.caption(
            f"Target Date: {goal['target_date']}"
        )

        if saved >= target:

            st.success(
                "🏆 Congratulations! Savings goal completed."
            )

        else:

            st.markdown("#### Add More Savings")

            with st.form(f"add_savings_form_{goal_id}"):

                additional_amount = st.number_input(
                    "Additional Savings Amount (₹)",
                    min_value=0.0,
                    max_value=remaining,
                    step=100.0,
                    format="%.2f",
                    key=f"additional_savings_{goal_id}"
                )

                add_submitted = st.form_submit_button(
                    "➕ Add Savings",
                    use_container_width=True
                )

            if add_submitted:

                if additional_amount <= 0:

                    st.error(
                        "Please enter an amount greater than zero."
                    )

                else:

                    success, message, completed, new_saved_amount = add_savings(
                        user_id,
                        goal_id,
                        additional_amount
                    )

                    if success:

                        # Create a notification only after
                        # the savings update is committed.

                        if completed:

                            create_notification(
                                user_id,
                                "Savings Goal Completed",
                                (
                                    f"Congratulations! Your '{goal_name}' "
                                    f"goal is completed. You have saved "
                                    f"₹{new_saved_amount:,.2f}."
                                ),
                                "Savings"
                            )

                        else:

                            create_notification(
                                user_id,
                                "Savings Updated",
                                (
                                    f"₹{additional_amount:,.2f} added to "
                                    f"'{goal_name}'. Your total saved amount "
                                    f"is now ₹{new_saved_amount:,.2f}."
                                ),
                                "Savings"
                            )

                        st.success(message)
                        st.rerun()

                    else:
                        st.error(message)

        st.markdown("---")

else:

    st.info("No savings goals created yet.")
