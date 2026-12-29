
import streamlit as st
import pandas as pd
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from database.db_connection import get_connection


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.html("""
<style>
.group-card {
    background: linear-gradient(135deg, #302541, #241c32);
    border: 1px solid rgba(212,197,247,0.16);
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 15px;
}
.group-heading {
    color: #f8f5ff;
    font-size: 30px;
    font-weight: 750;
}
.group-subtitle {
    color: #b9aec9;
    font-size: 15px;
}
</style>
""")

user = st.session_state.get("user")

if not user:
    st.warning("Please login to continue.")
    st.stop()

user_id = user["user_id"]

st.html("""
<div class="group-heading">👥 Group Expenses</div>
<div class="group-subtitle">
Manage shared expenses with friends and roommates.
</div>
""")


# ==================================================
# DATABASE FUNCTIONS
# ==================================================

def get_groups():
    connection = get_connection()

    if connection is None:
        return []

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT group_id, group_name
            FROM expense_groups
            WHERE owner_user_id = %s
            ORDER BY created_at DESC
        """, (user_id,))

        return cursor.fetchall()

    except Exception as error:
        st.error(f"Unable to load groups: {error}")
        return []

    finally:
        if cursor:
            cursor.close()
        connection.close()


def get_members(group_id):
    connection = get_connection()

    if connection is None:
        return []

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT member_id, member_name, member_email
            FROM group_members
            WHERE group_id = %s
            ORDER BY member_id
        """, (group_id,))

        return cursor.fetchall()

    except Exception as error:
        st.error(f"Unable to load members: {error}")
        return []

    finally:
        if cursor:
            cursor.close()
        connection.close()


def get_expenses(group_id):
    connection = get_connection()

    if connection is None:
        return []

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                ge.expense_id,
                ge.description,
                ge.amount,
                ge.expense_date,
                ge.paid_by_member_id,
                gm.member_name AS paid_by
            FROM group_expenses ge
            JOIN group_members gm
                ON ge.paid_by_member_id = gm.member_id
            WHERE ge.group_id = %s
            ORDER BY ge.expense_date DESC, ge.expense_id DESC
        """, (group_id,))

        return cursor.fetchall()

    except Exception as error:
        st.error(f"Unable to load expenses: {error}")
        return []

    finally:
        if cursor:
            cursor.close()
        connection.close()


def get_settlements(group_id):
    connection = get_connection()

    if connection is None:
        return []

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                s.settlement_id,
                s.amount,
                s.status,
                s.settled_at,
                fm.member_name AS from_member,
                tm.member_name AS to_member
            FROM group_settlements s
            JOIN group_members fm
                ON s.from_member_id = fm.member_id
            JOIN group_members tm
                ON s.to_member_id = tm.member_id
            WHERE s.group_id = %s
            ORDER BY s.settlement_id
        """, (group_id,))

        return cursor.fetchall()

    except Exception as error:
        st.error(f"Unable to load settlements: {error}")
        return []

    finally:
        if cursor:
            cursor.close()
        connection.close()


def create_group(group_name, creator_name):
    connection = get_connection()

    if connection is None:
        return False

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO expense_groups
            (owner_user_id, group_name)
            VALUES (%s, %s)
        """, (user_id, group_name))

        group_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO group_members
            (group_id, member_name)
            VALUES (%s, %s)
        """, (group_id, creator_name))

        connection.commit()
        return True

    except Exception as error:
        connection.rollback()
        st.error(f"Unable to create group: {error}")
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()


def add_member(group_id, member_name, member_email):
    connection = get_connection()

    if connection is None:
        return False

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO group_members
            (group_id, member_name, member_email)
            VALUES (%s, %s, %s)
        """, (group_id, member_name, member_email or None))

        connection.commit()
        return True

    except Exception as error:
        connection.rollback()
        st.error(f"Unable to add member: {error}")
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()


def add_expense(group_id, member_id, description, amount, expense_date):
    connection = get_connection()

    if connection is None:
        return False

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT member_id
            FROM group_members
            WHERE member_id = %s AND group_id = %s
        """, (member_id, group_id))

        if not cursor.fetchone():
            st.error("Invalid group member selected.")
            return False

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM group_settlements
            WHERE group_id = %s
        """, (group_id,))

        if cursor.fetchone()[0] > 0:
            st.error(
                "This group already has generated settlements. "
                "Complete the existing settlements before adding "
                "more expenses."
            )
            return False

        cursor.execute("""
            INSERT INTO group_expenses
            (group_id, paid_by_member_id, description, amount, expense_date)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            group_id,
            member_id,
            description,
            amount,
            expense_date
        ))

        connection.commit()
        return True

    except Exception as error:
        connection.rollback()
        st.error(f"Unable to add expense: {error}")
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()


# ==================================================
# BALANCE CALCULATION
# ==================================================

def calculate_member_balances(members, expenses):

    balances = {
        member["member_id"]: {
            "name": member["member_name"],
            "paid": Decimal("0.00"),
            "share": Decimal("0.00")
        }
        for member in members
    }

    member_count = len(members)

    if member_count == 0:
        return balances

    for expense in expenses:

        amount = Decimal(str(expense["amount"])).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        cents = int(amount * 100)

        base_share, remainder = divmod(
            cents,
            member_count
        )

        for index, member in enumerate(members):

            share_cents = base_share

            if index < remainder:
                share_cents += 1

            balances[member["member_id"]]["share"] += (
                Decimal(share_cents) / Decimal(100)
            )

        payer_id = expense["paid_by_member_id"]

        if payer_id in balances:
            balances[payer_id]["paid"] += amount

    return balances


# ==================================================
# GENERATE SETTLEMENTS
# ==================================================

def generate_settlements(group_id, members, balances):

    connection = get_connection()

    if connection is None:
        return False

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Verify that the group belongs to the logged-in user.
        cursor.execute("""
            SELECT group_id
            FROM expense_groups
            WHERE group_id = %s AND owner_user_id = %s
            FOR UPDATE
        """, (group_id, user_id))

        if not cursor.fetchone():
            raise Exception("Group ownership verification failed.")

        # Prevent duplicate settlement generation.
        cursor.execute("""
            SELECT settlement_id
            FROM group_settlements
            WHERE group_id = %s
            LIMIT 1
            FOR UPDATE
        """, (group_id,))

        if cursor.fetchone():
            connection.rollback()
            return False

        creditors = []
        debtors = []

        for member_id, details in balances.items():

            net = details["paid"] - details["share"]

            if net > 0:
                creditors.append({
                    "member_id": member_id,
                    "remaining": int(net * 100)
                })

            elif net < 0:
                debtors.append({
                    "member_id": member_id,
                    "remaining": int(abs(net) * 100)
                })

        total_credit = sum(x["remaining"] for x in creditors)
        total_debt = sum(x["remaining"] for x in debtors)

        if total_credit != total_debt:
            raise Exception(
                "Balance mismatch. Please check the expense calculations."
            )

        if total_credit == 0:
            connection.rollback()
            return False

        # Match each debtor with a creditor.
        for debtor in debtors:

            for creditor in creditors:

                if debtor["remaining"] <= 0:
                    break

                if creditor["remaining"] <= 0:
                    continue

                payment_cents = min(
                    debtor["remaining"],
                    creditor["remaining"]
                )

                payment_amount = Decimal(payment_cents) / Decimal(100)

                cursor.execute("""
                    INSERT INTO group_settlements
                    (
                        group_id,
                        from_member_id,
                        to_member_id,
                        amount,
                        status
                    )
                    VALUES (%s, %s, %s, %s, 'Pending')
                """, (
                    group_id,
                    debtor["member_id"],
                    creditor["member_id"],
                    payment_amount
                ))

                debtor["remaining"] -= payment_cents
                creditor["remaining"] -= payment_cents

        connection.commit()
        return True

    except Exception as error:
        connection.rollback()
        st.error(f"Unable to generate settlements: {error}")
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()


# ==================================================
# MARK SETTLEMENT AS COMPLETED
# ==================================================

def mark_settlement_as_settled(settlement_id, group_id):

    connection = get_connection()

    if connection is None:
        return False

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE group_settlements
            SET
                status = 'Settled',
                settled_at = NOW()
            WHERE settlement_id = %s
              AND group_id = %s
              AND status = 'Pending'
              AND group_id IN (
                  SELECT group_id
                  FROM expense_groups
                  WHERE owner_user_id = %s
              )
        """, (settlement_id, group_id, user_id))

        if cursor.rowcount == 0:
            connection.rollback()
            return False

        connection.commit()
        return True

    except Exception as error:
        connection.rollback()
        st.error(f"Unable to update settlement: {error}")
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()


# ==================================================
# CREATE GROUP
# ==================================================

st.subheader("➕ Create a New Group")

with st.form("create_group_form"):

    group_name = st.text_input(
        "Group Name",
        placeholder="Example: Hostel Room 204"
    )

    creator_name = st.text_input(
        "Your Name",
        placeholder="Enter your name"
    )

    create_button = st.form_submit_button(
        "Create Group",
        use_container_width=True
    )

    if create_button:

        if not group_name.strip() or not creator_name.strip():
            st.error("Please enter both group name and your name.")

        elif create_group(
            group_name.strip(),
            creator_name.strip()
        ):
            st.success("Group created successfully!")
            st.rerun()


st.divider()


# ==================================================
# SELECT GROUP
# ==================================================

groups = get_groups()

if not groups:
    st.info("No groups created yet. Create your first group above.")
    st.stop()

group_options = {
    f"{group['group_name']} (ID: {group['group_id']})":
    group["group_id"]
    for group in groups
}

selected_group_label = st.selectbox(
    "Select Your Group",
    list(group_options.keys())
)

selected_group_id = group_options[selected_group_label]

members = get_members(selected_group_id)
expenses = get_expenses(selected_group_id)
settlements = get_settlements(selected_group_id)


# ==================================================
# CALCULATE GROUP VALUES
# ==================================================

total_expense = sum(
    (
        Decimal(str(expense["amount"]))
        for expense in expenses
    ),
    Decimal("0.00")
)

member_balances = calculate_member_balances(
    members,
    expenses
)

members_who_owe = sum(
    1
    for details in member_balances.values()
    if details["paid"] - details["share"] < 0
)


# ==================================================
# GROUP DASHBOARD
# ==================================================

st.subheader("📊 Group Dashboard")

st.caption(f"Overview of {selected_group_label.split(' (ID:')[0]}")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric(
        "Total Group Expenses",
        f"₹{total_expense:,.2f}"
    )

with col2:
    st.metric("Total Members", len(members))

with col3:
    st.metric("Shared Expenses", len(expenses))

with col4:
    st.metric("Members Who Owe", members_who_owe)


st.divider()


# ==================================================
# GROUP MEMBERS
# ==================================================

st.subheader("👥 Group Members")

with st.expander("➕ Add a Member"):

    with st.form("add_member_form"):

        member_name = st.text_input(
            "Member Name",
            placeholder="Enter member name"
        )

        member_email = st.text_input(
            "Email (Optional)",
            placeholder="Enter email address"
        )

        member_button = st.form_submit_button(
            "Add Member",
            use_container_width=True
        )

        if member_button:

            if not member_name.strip():
                st.error("Please enter member name.")

            elif settlements:
                st.error(
                    "Members cannot be changed after settlements "
                    "have been generated."
                )

            elif add_member(
                selected_group_id,
                member_name.strip(),
                member_email.strip()
            ):
                st.success("Member added successfully!")
                st.rerun()


if members:

    member_columns = st.columns(3)

    for index, member in enumerate(members):

        with member_columns[index % 3]:

            st.markdown(
                f"""
                <div class="group-card">
                    <div style="font-size:25px;">👤</div>
                    <div style="font-weight:700;color:#f8f5ff;">
                        {member['member_name']}
                    </div>
                    <div style="font-size:12px;color:#b9aec9;">
                        Group Member
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )


st.divider()


# ==================================================
# ADD SHARED EXPENSE
# ==================================================

st.subheader("💸 Add Shared Expense")

if settlements:
    st.info(
        "Settlement records already exist. Adding new expenses "
        "or members is disabled for this group to protect its "
        "settlement history."
    )

elif len(members) < 2:
    st.info("Add at least one more member to start splitting expenses.")

if members and not settlements:

    member_names = {
        member["member_name"]: member["member_id"]
        for member in members
    }

    with st.form("add_group_expense_form"):

        expense_description = st.text_input(
            "Expense Description",
            placeholder="Example: Monthly groceries"
        )

        expense_amount = st.number_input(
            "Total Amount (₹)",
            min_value=0.01,
            step=10.0,
            format="%.2f"
        )

        paid_by_name = st.selectbox(
            "Who Paid?",
            list(member_names.keys())
        )

        expense_date = st.date_input(
            "Expense Date",
            value=date.today()
        )

        expense_button = st.form_submit_button(
            "Save Shared Expense",
            use_container_width=True
        )

        if expense_button:

            if not expense_description.strip():
                st.error("Please enter expense description.")

            elif len(members) < 2:
                st.error(
                    "Add at least two members before recording an expense."
                )

            elif add_expense(
                selected_group_id,
                member_names[paid_by_name],
                expense_description.strip(),
                round(expense_amount, 2),
                expense_date
            ):
                st.success("Shared expense added successfully!")
                st.rerun()


st.divider()


# ==================================================
# SHARED EXPENSE HISTORY
# ==================================================

st.subheader("📋 Shared Expense History")

if expenses:

    expense_df = pd.DataFrame(expenses)

    expense_df["amount"] = expense_df["amount"].apply(float)

    expense_df = expense_df.rename(columns={
        "description": "Description",
        "amount": "Amount (₹)",
        "expense_date": "Date",
        "paid_by": "Paid By"
    })

    st.dataframe(
        expense_df[
            ["Description", "Amount (₹)", "Date", "Paid By"]
        ],
        use_container_width=True,
        hide_index=True
    )

    st.metric(
        "Total Group Expenses",
        f"₹{total_expense:,.2f}"
    )

else:
    st.info("No shared expenses recorded yet.")


st.divider()


# ==================================================
# EXPENSE SPLIT & BALANCE SUMMARY
# ==================================================

st.subheader("⚖️ Expense Split & Balance Summary")

if expenses and members:

    balance_rows = []

    for details in member_balances.values():

        net_balance = details["paid"] - details["share"]

        if net_balance > 0:
            status = "Should Receive"
        elif net_balance < 0:
            status = "Owes"
        else:
            status = "Settled"

        balance_rows.append({
            "Member": details["name"],
            "Total Paid (₹)": float(details["paid"]),
            "Share (₹)": float(details["share"]),
            "Net Balance (₹)": float(net_balance),
            "Status": status
        })

    st.dataframe(
        pd.DataFrame(balance_rows),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Positive balance = member should receive money. "
        "Negative balance = member owes money."
    )

else:
    st.info("Add shared expenses to see each member's balance.")


st.divider()


# ==================================================
# SETTLEMENT TRACKING
# ==================================================

st.subheader("💳 Settlement Tracking")

st.write(
    "Generate payment instructions from the calculated group balances."
)

if not expenses or not members:

    st.info("Add group expenses before generating settlements.")

elif not settlements:

    st.warning(
        "No settlement records have been generated for this group yet."
    )

    if st.button(
        "🔄 Generate Settlements",
        use_container_width=True
    ):

        with st.spinner("Calculating settlement payments..."):

            success = generate_settlements(
                selected_group_id,
                members,
                member_balances
            )

        if success:
            st.success("Settlements generated successfully!")
            st.rerun()

        else:
            st.error(
                "Settlements were not generated. "
                "Please check the database or existing records."
            )

else:

    st.success("Settlement records are saved in your database.")

    pending_total = sum(
        (
            Decimal(str(item["amount"]))
            for item in settlements
            if item["status"] == "Pending"
        ),
        Decimal("0.00")
    )

    settled_total = sum(
        (
            Decimal(str(item["amount"]))
            for item in settlements
            if item["status"] == "Settled"
        ),
        Decimal("0.00")
    )

    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "Pending Payments",
            f"₹{pending_total:,.2f}"
        )

    with col2:
        st.metric(
            "Completed Payments",
            f"₹{settled_total:,.2f}"
        )

settled_total = sum(
    Decimal(str(item["amount"]))
    for item in settlements
    if item["status"] == "Settled"
)

pending_total = sum(
    Decimal(str(item["amount"]))
    for item in settlements
    if item["status"] == "Pending"
)


st.write("### Payment Details")

for item in settlements:
    with st.container(border=True):
        col1, col2 = st.columns([3, 1])

        with col1:
            st.write(
                f"**{item['from_member']} → {item['to_member']}**"
            )

            st.write(
                f"Amount: ₹{Decimal(str(item['amount'])):.2f}"
            )

        with col2:
            if item["status"] == "Pending":
                st.warning("Pending")

                if st.button(
                    "Mark as Settled",
                    key=f"settle_{item['settlement_id']}",
                    use_container_width=True
                ):
                    if mark_settlement_as_settled(
                        item["settlement_id"],
                        selected_group_id
                    ):
                        st.success("Payment marked as settled.")
                        st.rerun()
                    else:
                        st.error("Unable to update payment status.")

            else:
                st.success("Settled")

                if item["settled_at"]:
                    st.caption(
                        f"Completed: {item['settled_at']}"
                    )

st.divider()

st.write("### Settlement Summary")

st.write(f"Total completed: ₹{settled_total:,.2f}")
st.write(f"Total pending: ₹{pending_total:,.2f}")

if pending_total == 0:
    st.success("All generated settlement payments are completed.")

st.caption(
    "Settlement status records the payment confirmation entered "
    "in this app. It does not independently verify a bank transfer."
)


    