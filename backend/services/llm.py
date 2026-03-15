import os
import json
import re
from google import genai

def get_client(api_key: str | None = None):
    # Try the passed key first, then environment variable
    key_to_use = api_key or os.getenv("GEMINI_API_KEY", "")
    if not key_to_use or key_to_use == "your_api_key_here":
        print("WARNING: No valid Gemini API key found. Using mocks.")
        return None
    
    try:
        print(f"Initializing Gemini client with key starting with: {key_to_use[:8]}...")
        return genai.Client(api_key=key_to_use)
    except Exception as e:
        print(f"ERROR initializing Gemini client: {e}")
        return None


def parse_json_response(text: str) -> dict | list:
    """Extract JSON from Gemini response, handling markdown code blocks."""
    text = text.strip()
    json_match = re.search(r'```(?:json)?\s*\n?([\s\S]*?)\n?```', text)
    if json_match:
        text = json_match.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        json_match = re.search(r'[\[{][\s\S]*[\]}]', text)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass
    return {}


def generate_recommended_questions(schema_info: dict, api_key: str | None = None) -> list[str]:
    client = get_client(api_key)
    if not client:
        return _mock_recommended_questions(schema_info)

    columns_desc = ", ".join(
        [f"{c['name']} ({c['dtype']})" for c in schema_info.get("columns", [])]
    )
    prompt = f"""You are a Data Analyst AI. Given a dataset with columns: {columns_desc},
generate exactly 6 unique and insightful business questions about this specific data.
Return ONLY a JSON array of strings."""

    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt
        )
        questions = parse_json_response(response.text)
        if isinstance(questions, list) and len(questions) > 0:
            return questions[:6]
    except Exception as e:
        print(f"Gemini error: {e}")

    return _mock_recommended_questions(schema_info)


def generate_chart_configs(query: str, schema_info: dict, data_summary: dict,
                           conversation_context: list | None = None, api_key: str | None = None) -> dict:
    client = get_client(api_key)
    if not client:
        return _mock_chart_response(query, schema_info)

    columns_desc = ", ".join(
        [f"{c['name']} ({c['dtype']})" for c in schema_info.get("columns", [])]
    )

    prompt = f"""You are a Data Analyst AI. Your job is to answer the user's question using the provided dataset.

STEPS YOU MUST FOLLOW:
1. Understand the user's question: "{query}"
2. Identify which dataset columns are relevant to the question.
3. Ignore unrelated columns.
4. Generate charts ONLY using relevant columns.
5. Choose appropriate chart types:
   - Time trends (months, years, dates) -> Line chart
   - Category comparison -> Bar chart
   - Distribution/Proportions -> Pie chart
6. Ensure charts directly answer the user's question.
7. Generate insights based ONLY on the data in the charts.
8. If no relevant columns exist (e.g. user asks for 'sales' but data has 'temperature'), set the "error" field to: "The dataset does not contain the required data to answer this question."

DATASET CONTEXT:
- Columns: {columns_desc}
- Total Rows: {schema_info.get('row_count', 'unknown')}
- Statistics: {json.dumps(data_summary, default=str)}
- Sample Data: {json.dumps(schema_info.get('sample_rows', [])[:3], default=str)}

OUTPUT FORMAT (JSON ONLY):
{{
  "charts": [
    {{
      "chart_type": "bar|line|pie",
      "x_axis": "exact_column_name",
      "y_axis": "exact_column_name",
      "title": "Descriptive title",
      "aggregation": "sum|mean|count",
      "reasoning": "How this chart answers the question"
    }}
  ],
  "insights": {{
    "explain": "Analysis process explanation",
    "key_insights": ["Primary findings"],
    "opportunities": ["Strategic insights"],
    "risks": ["Potential concerns"]
  }},
  "follow_up_questions": ["Analytical question A", "Analytical question B"],
  "error": null
}}"""

    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt
        )
        result = parse_json_response(response.text)
        if isinstance(result, dict):
            return result
    except Exception as e:
        print(f"Gemini error: {e}")

    return _mock_chart_response(query, schema_info)


def generate_insights_from_data(query: str, chart_configs: list, data_summary: dict,
                                 schema_info: dict, api_key: str | None = None) -> dict:
    client = get_client(api_key)
    if not client:
        return _mock_insights()

    prompt = f"""You are a Data Analyst AI. Given:
Query: "{query}"
Chart configurations: {json.dumps(chart_configs, default=str)}
Data summary: {json.dumps(data_summary, default=str)}

Generate insights based ONLY on this data. Return ONLY JSON:
{{
  "explain": "Explanation of findings",
  "key_insights": ["3-5 specific insights"],
  "opportunities": ["2-3 strategic opportunities"],
  "risks": ["2-3 potential risks"]
}}"""

    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt
        )
        result = parse_json_response(response.text)
        if isinstance(result, dict):
            return result
    except Exception as e:
        print(f"Gemini error: {e}")

    return _mock_insights()


def generate_forecast(data: list, time_column: str, value_column: str, api_key: str | None = None) -> list:
    """Generate simple forecast data for time-series."""
    client = get_client(api_key)
    if not client:
        return _mock_forecast(data, time_column, value_column)

    prompt = f"""As a Data Analyst AI, generate a 5-period forecast for:
Time Column: "{time_column}"
Value Column: "{value_column}"
Data: {json.dumps(data[-10:], default=str)}
Return ONLY a JSON array of objects."""

    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=prompt
        )
        result = parse_json_response(response.text)
        if isinstance(result, list):
            return result
    except Exception as e:
        print(f"Forecast error: {e}")

    return _mock_forecast(data, time_column, value_column)


# ========== MOCK RESPONSES (for when API key not set) ==========

def _mock_recommended_questions(schema_info: dict) -> list[str]:
    cols = [c["name"] for c in schema_info.get("columns", [])]
    questions = []
    if len(cols) >= 2:
        questions.append(f"What is the distribution of {cols[0]}?")
        questions.append(f"Show the relationship between {cols[0]} and {cols[1]}")
    if len(cols) >= 3:
        questions.append(f"Compare {cols[1]} across different {cols[0]}")
        questions.append(f"What are the top 10 values of {cols[2]}?")
    questions.append("Show me the overall summary statistics")
    questions.append("What trends can you identify in this data?")
    return questions[:6]


def _mock_chart_response(query: str, schema_info: dict) -> dict:
    cols = [c["name"] for c in schema_info.get("columns", [])]
    numeric_cols = [c["name"] for c in schema_info.get("columns", [])
                    if c["dtype"] in ("int64", "float64", "int32", "float32", "number")]
    cat_cols = [c["name"] for c in schema_info.get("columns", [])
                if c["dtype"] in ("object", "string", "category")]

    x = cat_cols[0] if cat_cols else cols[0] if cols else "category"
    y = numeric_cols[0] if numeric_cols else cols[1] if len(cols) > 1 else "value"

    return {
        "charts": [
            {
                "chart_type": "bar",
                "title": f"{y} by {x}",
                "x_axis": x,
                "y_axis": y,
                "aggregation": "sum",
                "group_by": None,
                "reasoning": f"Bar chart chosen for categorical comparison of {y} across {x}."
            },
            {
                "chart_type": "pie",
                "title": f"Distribution of {y} by {x}",
                "x_axis": x,
                "y_axis": y,
                "aggregation": "sum",
                "group_by": None,
                "reasoning": f"Pie chart shows proportional distribution of {y}."
            }
        ],
        "insights": _mock_insights(),
        "follow_up_questions": [
            f"What are the top 5 {x} by {y}?",
            f"Show the trend of {y} over time",
            f"Break down {y} by another category"
        ],
        "error": None
    }


def _mock_insights() -> dict:
    return {
        "explain": "This analysis shows the distribution and comparison of key metrics across categories in your dataset. The charts highlight patterns and outliers.",
        "key_insights": [
            "The top category accounts for a significant portion of the total",
            "There is notable variation across different groups",
            "Several categories show above-average performance"
        ],
        "opportunities": [
            "Focus resources on high-performing segments to maximize returns",
            "Investigate underperforming categories for improvement potential"
        ],
        "risks": [
            "Over-reliance on top categories creates concentration risk",
            "Declining trends in certain segments may need attention"
        ]
    }


def _mock_forecast(data: list, time_col: str, value_col: str) -> list:
    if not data:
        return []
    values = [d.get(value_col, 0) for d in data[-5:] if d.get(value_col) is not None]
    if not values:
        return []
    avg = sum(values) / len(values)
    trend = (values[-1] - values[0]) / len(values) if len(values) > 1 else 0
    return [
        {time_col: f"Forecast_{i+1}", value_col: round(avg + trend * (i+1), 2)}
        for i in range(5)
    ]
