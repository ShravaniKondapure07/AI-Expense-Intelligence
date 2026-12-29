
import streamlit as st
import pytesseract
import re
import hashlib

from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from datetime import date, datetime
from database.db_connection import get_connection


# ==========================================
# PART 1: PAGE VALIDATION
# ==========================================

if not st.session_state.get("logged_in", False):
    st.warning("Please login to continue.")
    st.stop()

user = st.session_state.user
user_id = user["user_id"]

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


# ==========================================
# PART 2: PAGE HEADER
# ==========================================

st.html("""
<div class="dashboard-header">
    <div class="dashboard-eyebrow">
        SMART FINANCIAL MANAGEMENT
    </div>
    <h1>Receipt Scanner</h1>
    <p>
        Upload your receipt and automatically
        extract transaction details using OCR.
    </p>
</div>
""")


# ==========================================
# PART 3: IMAGE PREPROCESSING
# ==========================================

def preprocess_receipt(image):

    image = ImageOps.grayscale(image)

    width, height = image.size

    image = image.resize(
        (width * 2, height * 2),
        Image.Resampling.LANCZOS
    )

    image = ImageEnhance.Contrast(image).enhance(2.0)
    image = ImageEnhance.Sharpness(image).enhance(2.0)

    image = image.filter(ImageFilter.MedianFilter(size=3))

    return image


def perform_ocr(image):

    processed_image = preprocess_receipt(image)

    configs = [
        "--oem 3 --psm 6",
        "--oem 3 --psm 4",
        "--oem 3 --psm 11"
    ]

    results = []

    for config in configs:

        try:

            text = pytesseract.image_to_string(
                processed_image,
                config=config
            )

            if text.strip():
                results.append(text)

        except Exception:
            continue

    if not results:
        return ""

    return max(results, key=len)


# ==========================================
# PART 4: EXTRACTION FUNCTIONS
# ==========================================


def extract_merchant(text):

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # Known merchant names
    known_merchants = {
        "reliance": "Reliance SMART",
        "freshmart": "FreshMart",
        "fashion hub": "Fashion Hub",
        "fashionhub": "Fashion Hub",
    }

    # Check all OCR lines for known merchant names.
    for line in lines[:15]:

        lower_line = line.lower()

        for keyword, merchant_name in known_merchants.items():

            if keyword in lower_line:
                return merchant_name

    ignored_words = [
        "date", "bill", "invoice", "cashier",
        "time", "store", "branch", "receipt",
        "thank you", "visit again", "subtotal",
        "total", "payment", "upi", "phone",
        "address", "gstin", "tax", "discount",
        "barcode", "customer", "item"
    ]

    # Check the top portion of the receipt.
    for line in lines[:10]:

        cleaned = re.sub(
            r"[^a-zA-Z0-9 &.-]",
            "",
            line
        ).strip()

        lower_cleaned = cleaned.lower()

        if len(cleaned) < 4:
            continue

        if any(word in lower_cleaned for word in ignored_words):
            continue

        # Ignore lines containing mostly numbers.
        if not re.search(r"[a-zA-Z]{3,}", cleaned):
            continue

        # Ignore common OCR mistakes and short fragments.
        if lower_cleaned in ["van", "nan", "rn", "in", "ll"]:
            continue

        # Ignore date-like and numeric information.
        if re.search(r"\d{4,}", cleaned):
            continue

        return cleaned

    return "Unknown Merchant"

# ------------------------------------------
# DATE EXTRACTION HELPERS
# ------------------------------------------

def parse_date_value(value):

    value = value.strip()

    formats = [
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%d-%b-%Y",
        "%d-%B-%Y"
    ]

    for fmt in formats:

        try:

            extracted = datetime.strptime(
                value,
                fmt
            ).date()

            if extracted <= date.today():
                return extracted

        except ValueError:
            continue

    return None


def extract_dates_from_line(line):

    patterns = [
        r"\b\d{1,2}[-/.]\d{1,2}[-/.]\d{4}\b",
        r"\b\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\b",
        r"\b\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}\b",
        r"\b[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}\b",
        r"\b\d{1,2}-[A-Za-z]{3,9}-\d{4}\b"
    ]

    found_dates = []

    for pattern in patterns:

        matches = re.findall(
            pattern,
            line,
            re.IGNORECASE
        )

        for match in matches:

            parsed = parse_date_value(match)

            if parsed and parsed not in found_dates:
                found_dates.append(parsed)

    return found_dates


def extract_date(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # Priority 1:
    # Explicit bill, invoice or receipt date labels.

    primary_labels = [
        "bill date",
        "invoice date",
        "receipt date",
        "document date",
        "date of invoice",
        "date of bill",
        "issued date"
    ]

    for index, line in enumerate(lines):

        lower_line = line.lower()

        if any(label in lower_line for label in primary_labels):

            # First check the date on the same line.
            dates = extract_dates_from_line(line)

            if dates:
                return dates[0]

            # If the date is on the following line,
            # check the next two lines.
            for next_line in lines[index + 1:index + 3]:

                dates = extract_dates_from_line(next_line)

                if dates:
                    return dates[0]

    # Priority 2:
    # Other transaction-related date labels.

    secondary_labels = [
        "transaction date",
        "purchase date",
        "order date"
    ]

    for index, line in enumerate(lines):

        lower_line = line.lower()

        if any(label in lower_line for label in secondary_labels):

            dates = extract_dates_from_line(line)

            if dates:
                return dates[0]

            for next_line in lines[index + 1:index + 3]:

                dates = extract_dates_from_line(next_line)

                if dates:
                    return dates[0]

    # Priority 3:
    # Use another date only if no preferred
    # labelled date was found.

    ignored_labels = [
        "due date",
        "payment date",
        "next payment",
        "delivery date"
    ]

    for line in lines:

        lower_line = line.lower()

        if any(label in lower_line for label in ignored_labels):
            continue

        dates = extract_dates_from_line(line)

        if dates:
            return dates[0]

    # Priority 4:
    # Last fallback.

    return date.today()


def extract_amount(text):

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    # Priority 1: Total label and amount on same line

    for line in lines:

        if re.search(r"\bsubtotal\b", line, re.IGNORECASE):
            continue

        if re.search(
            r"\b(grand\s+total|net\s+amount|total)\b",
            line,
            re.IGNORECASE
        ):

            matches = re.findall(
                r"(?<!\d)\d[\d,]*(?:\.\d{1,2})?",
                line
            )

            if matches:

                try:
                    return float(matches[-1].replace(",", ""))
                except ValueError:
                    pass

    # Priority 2: Amount on the next line after Total

    for index, line in enumerate(lines):

        if re.search(r"\bsubtotal\b", line, re.IGNORECASE):
            continue

        if re.search(
            r"\b(grand\s+total|net\s+amount|total)\b",
            line,
            re.IGNORECASE
        ):

            for next_line in lines[index + 1:index + 4]:

                matches = re.findall(
                    r"(?<!\d)\d[\d,]*(?:\.\d{1,2})?",
                    next_line
                )

                if matches:

                    try:

                        amount = float(
                            matches[-1].replace(",", "")
                        )

                        if amount > 0:
                            return amount

                    except ValueError:
                        continue

    return 0.0


def suggest_category(text):

    text = text.lower()

    if any(word in text for word in [
        "milk", "bread", "eggs", "rice",
        "vegetable", "tomato", "grocery",
        "food", "restaurant", "water",
        "fruit", "chips"
    ]):
        return "Food"

    if any(word in text for word in [
        "petrol", "fuel", "bus", "train",
        "taxi", "transport"
    ]):
        return "Travel"

    if any(word in text for word in [
        "shirt", "shoes", "clothes",
        "shopping", "fashion"
    ]):
        return "Shopping"

    if any(word in text for word in [
        "medicine", "hospital", "pharmacy"
    ]):
        return "Healthcare"

    if any(word in text for word in [
        "electricity", "water bill", "internet",
        "recharge"
    ]):
        return "Bills & Utilities"

    if any(word in text for word in [
        "book", "notebook", "course", "school"
    ]):
        return "Education"

    return "Other"


# ==========================================
# PART 5: DATABASE SAVE FUNCTION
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

        return True, "Receipt transaction saved successfully!"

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
# PART 6: RECEIPT UPLOAD
# ==========================================

st.markdown("### 🧾 Upload Your Receipt")

uploaded_file = st.file_uploader(
    "Choose a receipt image",
    type=["png", "jpg", "jpeg"],
    key="receipt_file_uploader"
)

if uploaded_file is not None:

    image = Image.open(uploaded_file).convert("RGB")

    st.image(
        image,
        caption="Uploaded Receipt",
        use_container_width=True
    )

    file_hash = hashlib.sha256(
        uploaded_file.getvalue()
    ).hexdigest()

    if st.session_state.get("receipt_file_hash") != file_hash:

        st.session_state["receipt_file_hash"] = file_hash
        st.session_state.pop("receipt_ocr_text", None)

    if st.button(
        "Extract Receipt Details",
        use_container_width=True
    ):

        try:

            with st.spinner("Reading and analysing receipt..."):

                extracted_text = perform_ocr(image)

                if not extracted_text.strip():

                    st.error(
                        "No text detected. Please upload a clearer receipt."
                    )

                else:

                    merchant = extract_merchant(extracted_text)
                    amount = extract_amount(extracted_text)
                    extracted_date = extract_date(extracted_text)
                    category = suggest_category(extracted_text)

                    st.session_state["receipt_ocr_text"] = extracted_text

                    st.session_state["receipt_merchant"] = merchant
                    st.session_state["receipt_amount"] = amount
                    st.session_state["receipt_date"] = extracted_date
                    st.session_state["receipt_category"] = category

                    st.session_state["receipt_description"] = (
                        "Receipt purchase"
                    )

                    st.success(
                        "Receipt details extracted successfully!"
                    )

        except Exception as error:

            st.error(f"OCR Error: {error}")


# ==========================================
# PART 7: EDIT AND CONFIRM DETAILS
# ==========================================

if "receipt_ocr_text" in st.session_state:

    st.markdown("---")
    st.markdown("### ✨ Extracted Transaction Details")

    st.info(
        "Please verify the extracted information. "
        "You can edit any field before saving."
    )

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

    if st.session_state.get("receipt_category") not in categories:
        st.session_state["receipt_category"] = "Other"

    with st.form("receipt_transaction_form"):

        merchant = st.text_input(
            "Shop / Merchant Name",
            key="receipt_merchant"
        )

        amount = st.number_input(
            "Total Amount (₹)",
            min_value=0.0,
            step=10.0,
            format="%.2f",
            key="receipt_amount"
        )

        category = st.selectbox(
            "Expense Category",
            categories,
            key="receipt_category"
        )

        transaction_date = st.date_input(
            "Transaction Date",
            max_value=date.today(),
            key="receipt_date"
        )

        transaction_type = "Expense"

        description = st.text_input(
            "Description",
            key="receipt_description"
        )

        submitted = st.form_submit_button(
            "Confirm & Save Transaction",
            use_container_width=True
        )

    if submitted:

        if amount <= 0:

            st.error(
                "Amount could not be extracted correctly. "
                "Please enter the correct amount manually."
            )

        elif not merchant.strip():

            st.error("Please enter the merchant name.")

        else:

            final_description = (
                f"{description.strip()} - {merchant.strip()}"
            )

            success, message = save_transaction(
                user_id,
                transaction_type,
                amount,
                category,
                final_description,
                transaction_date
            )

            if success:

                st.success(message)

                st.session_state.pop("receipt_ocr_text", None)

                st.page_link(
                    "pages/Transactions.py",
                    label="View Transactions",
                    icon="📋"
                )

            else:

                st.error(message)


# ==========================================
# PART 8: ORIGINAL OCR TEXT
# ==========================================

if "receipt_ocr_text" in st.session_state:

    with st.expander("View Original Extracted Text"):

        st.text(
            st.session_state["receipt_ocr_text"]
        )
