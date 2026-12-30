# ✦ AI Expense Intelligence

AI Expense Intelligence is a personal finance management application developed using Python and Streamlit. It helps users manage their expenses, track budgets and savings goals, scan receipts, split group expenses, and analyze spending patterns using AI.

## Features

### 1. User Authentication
- User registration and login.
- Individual user accounts.

### 2. Financial Dashboard
- Overview of financial activities.
- Income and expense summaries.
- Visual representation of financial data.

### 3. Transaction Management
- Add income and expense transactions.
- View transaction history.
- Organize transactions by category.

### 4. Receipt Scanner
- Upload receipt images.
- Extract receipt information using OCR.
- Review and save extracted transaction details.

### 5. Budget and Savings
- Set category-wise budgets.
- Monitor expenses against budgets.
- Create and track savings goals.

### 6. Group Expenses
- Record shared expenses.
- Manage group expense records.
- View group-wise expense summaries.

### 7. AI-Powered Insights
- Analyze spending patterns.
- Generate expense management suggestions.
- Receive savings recommendations using Google Gemini AI.

### 8. Reports
- View financial summaries.
- Analyze income and expenses.
- Visualize data using interactive charts.
- Export reports in CSV, Excel, and PDF formats.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Application development |
| Streamlit | User interface |
| MySQL | Database management |
| Pandas | Data analysis |
| NumPy | Numerical operations |
| Plotly | Interactive visualizations |
| Google Gemini AI | AI-powered insights |
| Pillow | Image processing |
| Pytesseract | Receipt OCR |
| Scikit-learn | Machine learning |
| OpenPyXL | Excel report generation |
| ReportLab | PDF generation |
| Python-dotenv | Environment configuration |

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/ShravaniKondapure07/AI-Expense-Intelligence.git
```

### 2. Open the Project Folder

```bash
cd AI-Expense-Intelligence
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate the Environment

For Windows CMD:

```bash
venv\Scripts\activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure Environment Variables

Create a `.env` file in the project root:

```env
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=expense_intelligence
GEMINI_API_KEY=your_gemini_api_key
```

Use your own MySQL credentials and Gemini API key. Never upload your `.env` file to GitHub.

### 7. Database Configuration

- Install and start MySQL.
- Configure the database connection.
- Ensure the `expense_intelligence` database is available.
- Make sure the required database tables are initialized.

### 8. Configure Tesseract OCR

Install Tesseract OCR and ensure it is accessible to the application through its configured executable path.

### 9. Run the Application

```bash
streamlit run app.py
```

## Project Structure

```text
AI_Expense_Intelligence/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── assets/
├── database/
├── modules/
└── pages/
```

## Future Enhancements

- Online application deployment.
- Enhanced financial analytics.
- Improved receipt data extraction.
- Additional personalized financial insights.

## Author

**Shravani Kondapure**

GitHub: [ShravaniKondapure07](https://github.com/ShravaniKondapure07)

---

*AI Expense Intelligence – A smarter approach to personal expense management.*