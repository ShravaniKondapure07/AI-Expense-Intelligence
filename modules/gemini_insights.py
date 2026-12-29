
import os
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types


# --------------------------------------------------
# GEMINI CONFIGURATION
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gemini-3.5-flash-lite"


# --------------------------------------------------
# RESPONSE VALIDATION
# --------------------------------------------------

def validate_recommendations(data):

    if not isinstance(data, dict):
        return None

    required_keys = [
        "spending_patterns",
        "expense_management",
        "savings_suggestions"
    ]

    for key in required_keys:

        if key not in data:
            return None

        if not isinstance(data[key], list):
            return None

        if not all(isinstance(item, str) for item in data[key]):
            return None

    return data


# --------------------------------------------------
# GENERATE PERSONALIZED RECOMMENDATIONS
# --------------------------------------------------

def generate_spending_recommendations(financial_summary):

    if not API_KEY:
        return None, "Gemini API key not found. Check your .env file."

    try:

        client = genai.Client(api_key=API_KEY)

        prompt = f"""
You are a personal expense analysis assistant.

Analyze this financial summary:

{json.dumps(financial_summary, ensure_ascii=False)}

Generate practical recommendations in these three sections:

1. Spending patterns and category attention
2. Expense management and savings suggestions
3. Useful savings suggestions

Provide 1-2 concise points in each section.

Rules:
- Use simple professional English.
- Use only the supplied financial information.
- Never invent transactions or financial details.
- Zero recorded income does not mean the user has no income source.
- If income is zero, mention that no income transactions are recorded.
- Do not include currency amounts in recommendations.
- Do not use dollar symbols or USD.
- Avoid extreme spending restrictions.
- Do not provide investment or loan advice.

Return all three sections in the required JSON structure.
"""

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema={
                    "type": "OBJECT",
                    "properties": {
                        "spending_patterns": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"}
                        },
                        "expense_management": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"}
                        },
                        "savings_suggestions": {
                            "type": "ARRAY",
                            "items": {"type": "STRING"}
                        }
                    },
                    "required": [
                        "spending_patterns",
                        "expense_management",
                        "savings_suggestions"
                    ]
                }
            )
        )

        # First try structured parsed response
        recommendations = getattr(response, "parsed", None)

        # Fallback to JSON text
        if recommendations is None and response.text:

            recommendations = json.loads(response.text)

        # Validate final response
        recommendations = validate_recommendations(
            recommendations
        )

        if recommendations is None:
            return None, (
                "Gemini response did not contain all three "
                "required recommendation sections. Please try again."
            )

        return recommendations, None

    except json.JSONDecodeError:
        return None, "Gemini returned invalid JSON. Please try again."

    except Exception as error:
        return None, f"Unable to generate recommendations: {error}"
