import html
from datetime import date

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import LinearRegression

from database.db_connection import get_connection
from modules.gemini_insights import generate_spending_recommendations


# ==========================================================
# COMPACT PREMIUM FINTECH - AI INSIGHTS
# ==========================================================

st.html("""
<style>
[data-testid="stMainBlockContainer"] {
    max-width: 1500px;
    padding-top: .45rem !important;
    padding-bottom: .35rem !important;
}
.ai-header {
    background: linear-gradient(110deg, #302541, #241c32 58%, #35234b);
    border: 1px solid rgba(185,154,255,.22);
    border-radius: 15px;
    padding: 13px 19px;
    margin-bottom: 10px;
}
.ai-tag {
    color: #d4c5f7;
    font-size: 9px;
    font-weight: 750;
    letter-spacing: 1.2px;
    margin-bottom: 3px;
}
.ai-title {
    color: #fff;
    font-size: 23px;
    line-height: 1.2;
    font-weight: 800;
    margin: 0;
}
.ai-subtitle {
    color: #c3b5d8;
    font-size: 11px;
    margin-top: 3px;
}
.section-heading {
    color: #f8f5ff;
    font-size: 14px;
    font-weight: 750;
    margin: 5px 0 2px 0;
}
.section-note {
    color: #a99abf;
    font-size: 10px;
    margin-bottom: 4px;
}
.fin-card {
    background: linear-gradient(145deg, #302541, #241c32);
    border: 1px solid rgba(212,197,247,.14);
    border-radius: 12px;
    padding: 10px 13px;
    min-height: 78px;
}
.fin-label {
    color: #b9aec9;
    font-size: 10px;
    font-weight: 650;
    margin-bottom: 5px;
}
.fin-value {
    color: #fff;
    font-size: 21px;
    font-weight: 800;
    line-height: 1.15;
}
.fin-note {
    color: #a99abf;
    font-size: 9px;
    margin-top: 4px;
}
.mini-card {
    background: linear-gradient(145deg, #302541, #241c32);
    border: 1px solid rgba(212,197,247,.14);
    border-radius: 11px;
    padding: 9px 11px;
    margin: 4px 0;
}
.mini-title {
    color: #d4c5f7;
    font-size: 11px;
    font-weight: 750;
    margin-bottom: 3px;
}
.mini-text {
    color: #f8f5ff;
    font-size: 10px;
    line-height: 1.4;
}
.prediction-card {
    background: linear-gradient(135deg, #38274f, #241c32);
    border: 1px solid rgba(185,154,255,.25);
    border-radius: 12px;
    padding: 12px;
    margin-top: 5px;
}
.prediction-label {
    color: #c3b5d8;
    font-size: 9px;
    font-weight: 700;
}
.prediction-value {
    color: #d4c5f7;
    font-size: 23px;
    font-weight: 800;
    margin: 3px 0;
}
.prediction-note {
    color: #b9aec9;
    font-size: 10px;
    line-height: 1.35;
}
[data-testid="stMetric"] {
    background: #241c32;
    border: 1px solid rgba(212,197,247,.13);
    border-radius: 10px;
    padding: 8px 10px;
}
[data-testid="stMetricLabel"] {font-size: 10px;}
[data-testid="stMetricValue"] {font-size: 18px;}
[data-testid="stPlotlyChart"] {margin-bottom: -13px;}
.stButton > button {
    min-height: 34px;
    border-radius: 9px;
    font-size: 11px;
}
[data-testid="stExpander"] {
    border: 1px solid rgba(185,154,255,.2);
    border-radius: 11px;
    background: rgba(48,37,65,.45);
}
hr {margin: 7px 0 !important; border-color: rgba(212,197,247,.12);}
@media (max-width: 800px) {
    .ai-title {font-size: 20px;}
    .fin-value {font-size: 18px;}
}
</style>
""")

# User validation
user = st.session_state.get("user")
if not user:
    st.warning("Please login to continue.")
    st.stop()

user_id = user["user_id"]

# Header
st.html("""
<div class="ai-header">
  <div class="ai-tag">PREMIUM FINANCIAL ANALYTICS</div>
  <div class="ai-title">✦ AI Expense Intelligence</div>
  <div class="ai-subtitle">A compact view of your spending patterns and financial activity.</div>
</div>
""")


# ==========================================================
# DATA
# ==========================================================

@st.cache_data(ttl=30, show_spinner=False)
def fetch_transactions(uid):
    connection = get_connection()
    if connection is None:
        return None
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT transaction_id, transaction_type, amount, category,
                   description, transaction_date
            FROM transactions
            WHERE user_id = %s
            ORDER BY transaction_date ASC
        """, (uid,))
        return pd.DataFrame(cursor.fetchall())
    except Exception as error:
        st.error(f"Unable to fetch transactions: {error}")
        return None
    finally:
        if cursor:
            cursor.close()
        connection.close()


df = fetch_transactions(user_id)
if df is None:
    st.error("Unable to load financial data.")
    st.stop()

if df.empty:
    st.info("No financial transactions are available yet. Add income or expenses to generate AI insights.")
    st.page_link("pages/Add_Transaction.py", label="➕ Add Your First Transaction")
    st.stop()

df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0)
df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce")
df = df.dropna(subset=["transaction_date"]).copy()
df["category"] = (
    df["category"].fillna("Other").astype(str).str.strip().replace("", "Other")
)
if df.empty:
    st.info("No valid transaction dates are available.")
    st.stop()


# ==========================================================
# CALCULATIONS
# ==========================================================

today = date.today()
current_month, current_year = today.month, today.year
if current_month == 1:
    previous_month, previous_year = 12, current_year - 1
else:
    previous_month, previous_year = current_month - 1, current_year

current_data = df[
    (df["transaction_date"].dt.month == current_month)
    & (df["transaction_date"].dt.year == current_year)
]
previous_data = df[
    (df["transaction_date"].dt.month == previous_month)
    & (df["transaction_date"].dt.year == previous_year)
]

current_income = current_data.loc[
    current_data["transaction_type"] == "Income", "amount"
].sum()
current_expense = current_data.loc[
    current_data["transaction_type"] == "Expense", "amount"
].sum()
current_balance = current_income - current_expense
previous_expense = previous_data.loc[
    previous_data["transaction_type"] == "Expense", "amount"
].sum()

expense_change = (
    ((current_expense - previous_expense) / previous_expense) * 100
    if previous_expense > 0 else None
)
month_name = today.strftime("%B %Y")
expense_data = current_data[current_data["transaction_type"] == "Expense"].copy()
category_data = (
    expense_data.groupby("category")["amount"].sum().sort_values(ascending=False)
    if not expense_data.empty else pd.Series(dtype=float)
)


# ==========================================================
# CHART HELPERS
# ==========================================================

PLOT_BG = "rgba(0,0,0,0)"
GRID_COLOR = "rgba(212,197,247,.10)"
TEXT_COLOR = "#d4c5f7"
def style_chart(fig, height=190):

    fig.update_layout(
        height=height,

        paper_bgcolor=PLOT_BG,
        plot_bgcolor=PLOT_BG,

        font=dict(
            family="Arial",
            color="#F8F5FF",
            size=11
        ),

        margin=dict(
            l=12,
            r=12,
            t=22,
            b=15
        ),

        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            font=dict(
                family="Arial",
                color="#FFFFFF",
                size=11
            ),
            title_font=dict(
                color="#D4C5F7",
                size=11
            )
        ),

        hoverlabel=dict(
            bgcolor="#302541",
            font_color="#FFFFFF",
            font_size=12
        )
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        tickfont=dict(
            family="Arial",
            color="#F8F5FF",
            size=10
        ),
        title_font=dict(
            color="#D4C5F7",
            size=11
        )
    )

    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(212,197,247,0.15)",
        zeroline=False,
        tickfont=dict(
            family="Arial",
            color="#F8F5FF",
            size=10
        ),
        title_font=dict(
            color="#D4C5F7",
            size=11
        )
    )

    return fig

# ==========================================================
# TOP SUMMARY
# ==========================================================

st.markdown(f"**{month_name} · Monthly Overview**")

metric1, metric2, metric3 = st.columns(3)
cards = [
    (metric1, "💰 TOTAL INCOME", current_income, "#64d6b0", "Recorded income"),
    (metric2, "💸 TOTAL EXPENSES", current_expense, "#ff806e", "Recorded spending"),
    (metric3, "✦ REMAINING BALANCE", current_balance,
     "#64d6b0" if current_balance >= 0 else "#ff806e", "Income minus expenses"),
]
for column, label, value, color, note in cards:
    with column:
        st.html(f"""
        <div class="fin-card">
          <div class="fin-label">{label}</div>
          <div class="fin-value" style="color:{color};">₹{value:,.2f}</div>
          <div class="fin-note">{note}</div>
        </div>
        """)


# ==========================================================
# ROW 1: CATEGORY + MONTHLY COMPARISON
# ==========================================================

left, right = st.columns(2, gap="medium")

with left:
    st.markdown('<div class="section-heading">📌 Spending by Category</div>', unsafe_allow_html=True)
    if not expense_data.empty:
        category_df = category_data.rename_axis("Category").reset_index(name="Amount")
        fig_category = px.pie(
            category_df, names="Category", values="Amount", hole=0.62,
            color_discrete_sequence=[
                "#9865ed", "#ff806e", "#64cfe0", "#b99aff", "#e8b86d", "#64d6b0"
            ],
        )
        fig_category.update_traces(
            textposition="inside", textinfo="percent",
            hovertemplate="<b>%{label}</b><br>₹%{value:,.2f}<extra></extra>",
        )
        fig_category.update_layout(showlegend=True)
        st.plotly_chart(style_chart(fig_category, 190), use_container_width=True,
                        config={"displayModeBar": False})
        if len(category_data):
            top_category = str(category_data.index[0])
            top_amount = float(category_data.iloc[0])
            share = (top_amount / current_expense * 100) if current_expense else 0
            st.markdown(
                f'<div class="mini-card"><div class="mini-title">Highest category · '
                f'{html.escape(top_category)}</div><div class="mini-text">'
                f'₹{top_amount:,.2f} · {share:.1f}% of this month’s expenses</div></div>',
                unsafe_allow_html=True,
            )
    else:
        st.info("No expenses recorded this month.")

with right:
    st.markdown('<div class="section-heading">📅 Monthly Comparison</div>', unsafe_allow_html=True)
    comparison_df = pd.DataFrame({
        "Month": [
            date(previous_year, previous_month, 1).strftime("%b %Y"),
            month_name,
        ],
        "Expenses": [previous_expense, current_expense],
    })
    fig_comparison = px.bar(
        comparison_df, x="Month", y="Expenses", color="Month",
        text="Expenses", color_discrete_sequence=["#b99aff", "#ff806e"],
    )
    fig_comparison.update_traces(
        texttemplate="₹%{y:,.0f}", textposition="outside",
        hovertemplate="%{x}<br>Expenses: ₹%{y:,.2f}<extra></extra>",
    )
    fig_comparison.update_layout(
        showlegend=False, xaxis_title="", yaxis_title="Amount (₹)"
    )
    st.plotly_chart(style_chart(fig_comparison, 190), use_container_width=True,
                    config={"displayModeBar": False})
    if expense_change is None:
        comparison_text = "No previous-month expense data for percentage comparison."
    else:
        direction = "higher" if expense_change > 0 else "lower"
        comparison_text = f"Spending is {abs(expense_change):.1f}% {direction} than last month."
    st.markdown(
        f'<div class="mini-card"><div class="mini-title">Month-on-month insight</div>'
        f'<div class="mini-text">{comparison_text}</div></div>',
        unsafe_allow_html=True,
    )


# ==========================================================
# SIX-MONTH TREND + PREDICTION
# ==========================================================

today_ts = pd.Timestamp(today)
six_months_ago = pd.Timestamp(today.replace(day=1)) - pd.DateOffset(months=5)
month_order = pd.period_range(
    start=six_months_ago.strftime("%Y-%m"),
    end=today.strftime("%Y-%m"), freq="M"
)
recent_data = df[
    (df["transaction_type"] == "Expense")
    & (df["transaction_date"] >= six_months_ago)
    & (df["transaction_date"] <= today_ts)
].copy()

if not recent_data.empty:
    recent_data["Month"] = recent_data["transaction_date"].dt.to_period("M")
    monthly_values = recent_data.groupby("Month")["amount"].sum().reindex(
        month_order, fill_value=0
    )
else:
    monthly_values = pd.Series(0.0, index=month_order)

trend_df = pd.DataFrame({
    "Month": [period.strftime("%b") for period in month_order],
    "Expenses": monthly_values.values,
})

prediction_available = False
predicted_expense = None
next_month = (month_order[-1] + 1).strftime("%B %Y")
months_with_expenses = int((monthly_values > 0).sum())

if months_with_expenses >= 4:
    X = np.arange(len(monthly_values)).reshape(-1, 1)
    y = monthly_values.values.astype(float)
    model = LinearRegression()
    model.fit(X, y)
    predicted_expense = max(
        0, round(float(model.predict(np.array([[len(monthly_values)]]))[0]), 2)
    )
    prediction_available = True

trend_col, prediction_col = st.columns(2, gap="medium")

with trend_col:
    st.markdown('<div class="section-heading">📈 Six-Month Spending Trend</div>',
                unsafe_allow_html=True)
    fig_trend = px.area(trend_df, x="Month", y="Expenses", markers=True)
    fig_trend.update_traces(
        line=dict(color="#b99aff", width=2),
        marker=dict(size=5, color="#ff806e"),
        fillcolor="rgba(152,101,237,.20)",
        hovertemplate="%{x}<br>Expenses: ₹%{y:,.2f}<extra></extra>",
    )
    fig_trend.update_layout(showlegend=False, xaxis_title="", yaxis_title="Amount (₹)")
    st.plotly_chart(style_chart(fig_trend, 185), use_container_width=True,
                    config={"displayModeBar": False})

with prediction_col:
    st.markdown('<div class="section-heading">🔮 Expense Prediction</div>',
                unsafe_allow_html=True)
    if prediction_available:
        st.html(f"""
        <div class="prediction-card">
          <div class="prediction-label">ESTIMATED EXPENSE · {next_month.upper()}</div>
          <div class="prediction-value">₹{predicted_expense:,.2f}</div>
          <div class="prediction-note">Linear Regression estimate from the last six months.
          This is an estimate, not a guaranteed future expense.</div>
        </div>
        """)
        prediction_df = pd.DataFrame({
            "Month": [p.strftime("%b") for p in month_order] + [next_month[:3]],
            "Actual": list(monthly_values.values) + [np.nan],
            "Estimate": [np.nan] * len(monthly_values) + [predicted_expense],
        })
        fig_prediction = go.Figure()
        fig_prediction.add_trace(go.Scatter(
            x=prediction_df["Month"], y=prediction_df["Actual"],
            mode="lines+markers", name="Actual",
            line=dict(color="#64cfe0", width=2), marker=dict(size=5),
        ))
        fig_prediction.add_trace(go.Scatter(
            x=prediction_df["Month"], y=prediction_df["Estimate"],
            mode="markers", name="Estimate",
            marker=dict(color="#ff806e", size=10, symbol="diamond"),
        ))
        fig_prediction.update_layout(xaxis_title="", yaxis_title="Amount (₹)")
        st.plotly_chart(style_chart(fig_prediction, 125), use_container_width=True,
                        config={"displayModeBar": False})
    else:
        st.html(f"""
        <div class="prediction-card">
          <div class="prediction-label">MACHINE LEARNING STATUS</div>
          <div class="prediction-value" style="font-size:19px;">Building History</div>
          <div class="prediction-note">Recorded expenses in at least 4 different months
          within the last 6 months are needed. Current active months: {months_with_expenses}.</div>
        </div>
        """)


# ==========================================================
# SMART SPENDING SUGGESTIONS
# ==========================================================

suggestions = []
if current_expense == 0:
    suggestions.append(("No expenses yet", "Record expenses to start your spending analysis."))
else:
    if current_income > 0 and current_expense > current_income:
        suggestions.append((
            "Expenses exceed recorded income",
            "Recorded expenses are higher than recorded income this month. Review your transactions.",
        ))
    elif current_income > 0:
        suggestions.append((
            "Income and expenses",
            f"Recorded income exceeds expenses by ₹{current_balance:,.2f} this month.",
        ))

    if not category_data.empty:
        top_category = str(category_data.index[0])
        top_share = float(category_data.iloc[0] / current_expense * 100)
        if top_share >= 40:
            suggestions.append((
                "Category concentration",
                f"{top_category} represents {top_share:.1f}% of recorded expenses.",
            ))
        else:
            suggestions.append((
                "Spending distribution",
                "Expenses are spread across multiple categories.",
            ))

    if expense_change is not None and expense_change > 20:
        suggestions.append((
            "Spending increased",
            f"Recorded expenses are {expense_change:.1f}% higher than last month.",
        ))
    elif expense_change is not None and expense_change < 0:
        suggestions.append((
            "Spending decreased",
            f"Recorded expenses are {abs(expense_change):.1f}% lower than last month.",
        ))

st.markdown('<div class="section-heading">💡 Smart Spending Suggestions</div>',
            unsafe_allow_html=True)
if suggestions:
    suggestion_cols = st.columns(min(2, len(suggestions)))
    for index, (heading, message) in enumerate(suggestions):
        with suggestion_cols[index % len(suggestion_cols)]:
            st.markdown(
                f'<div class="mini-card"><div class="mini-title">{html.escape(heading)}</div>'
                f'<div class="mini-text">{html.escape(message)}</div></div>',
                unsafe_allow_html=True,
            )


# ==========================================================
# GEMINI - COLLAPSED BY DEFAULT
# ==========================================================

if not isinstance(st.session_state.get("gemini_recommendations"), dict):
    st.session_state["gemini_recommendations"] = None

category_summary = {
    str(category): round(float(amount), 2)
    for category, amount in expense_data.groupby("category")["amount"].sum().items()
} if not expense_data.empty else {}

financial_summary = {
    "Current Month": month_name,
    "Total Income": round(float(current_income), 2),
    "Total Expenses": round(float(current_expense), 2),
    "Remaining Balance": round(float(current_balance), 2),
    "Previous Month Expenses": round(float(previous_expense), 2),
    "Expense Change Percentage": (
        round(float(expense_change), 2) if expense_change is not None else "Not available"
    ),
    "Category-wise Expenses": category_summary,
}

with st.expander("🤖 Gemini AI Financial Advisor · Generate detailed recommendations",
                 expanded=False):
    st.caption("Gemini reviews your recorded financial activity and returns observations and suggestions.")
    if st.button("✦ Generate AI Financial Recommendations", use_container_width=True):
        st.session_state["gemini_recommendations"] = None
        with st.spinner("Gemini AI is analyzing your financial activity..."):
            recommendations, error = generate_spending_recommendations(financial_summary)
        if error:
            st.error(error)
        elif isinstance(recommendations, dict):
            st.session_state["gemini_recommendations"] = recommendations
            st.success("Your AI recommendations are ready.")
        else:
            st.error("Gemini returned an invalid response. Please try again.")

    recommendations = st.session_state.get("gemini_recommendations")
    if isinstance(recommendations, dict):
        ai_cols = st.columns(3)
        sections = [
            ("Spending Patterns", "spending_patterns"),
            ("Expense Management", "expense_management"),
            ("Savings Suggestions", "savings_suggestions"),
        ]
        for col, (heading, key) in zip(ai_cols, sections):
            with col:
                st.markdown(f"**{heading}**")
                items = recommendations.get(key, [])
                if isinstance(items, list) and items:
                    for item in items:
                        st.markdown(f"- {item}")
                else:
                    st.caption("No suggestions available.")
        st.caption("AI-generated information is based on available records and is for general guidance.")
