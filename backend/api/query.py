from fastapi import APIRouter, Request
from models.schemas import QueryRequest
from services.llm import generate_chart_configs, generate_forecast
from services.data_processor import (
    get_dataset, compute_data_summary, execute_chart_query,
    apply_filters, detect_time_series
)

router = APIRouter()


@router.post("/query")
async def process_query(request: QueryRequest, req: Request):
    """Process a natural language query and return chart configs with data."""
    api_key = req.headers.get("x-api-key")
    
    try:
        df = get_dataset(request.dataset_id)
        if df is None:
            return {
                "error": "Dataset not found. Please re-upload your file.",
                "charts": [],
                "insights": {},
                "follow_up_questions": [],
                "success": False
            }

        # Apply any filters from request
        filters = request.schema_info.get("active_filters", {})
        if filters:
            df = apply_filters(df, filters)

        # Compute data summary for AI context
        data_summary = compute_data_summary(df)

        # Generate chart configurations using AI
        ai_response = generate_chart_configs(
            query=request.query,
            schema_info=request.schema_info,
            data_summary=data_summary,
            conversation_context=request.conversation_context,
            api_key=api_key
        )

        # Check for errors from AI
        if ai_response.get("error"):
            return {
                "error": ai_response["error"],
                "charts": [],
                "insights": ai_response.get("insights", {}),
                "follow_up_questions": ai_response.get("follow_up_questions", []),
                "success": False
            }

        # Execute each chart config against actual data
        charts = []
        for chart_config in ai_response.get("charts", []):
            chart_data = execute_chart_query(df, chart_config)
            chart_config["data"] = chart_data
            charts.append(chart_config)

        # Check for time-series and generate forecast if applicable
        time_col, value_col = detect_time_series(df)
        forecast_data = None
        if time_col and value_col:
            try:
                ts_data = df.sort_values(time_col).groupby(time_col)[value_col].sum().reset_index()
                import json
                ts_records = json.loads(ts_data.to_json(orient="records", default_handler=str))
                forecast_data = generate_forecast(ts_records, time_col, value_col, api_key=api_key)
            except Exception:
                forecast_data = None

        return {
            "charts": charts,
            "insights": ai_response.get("insights", {}),
            "follow_up_questions": ai_response.get("follow_up_questions", []),
            "forecast": forecast_data,
            "success": True
        }

    except Exception as e:
        return {
            "error": f"Failed to process query: {str(e)}",
            "charts": [],
            "insights": {},
            "follow_up_questions": [],
            "success": False
        }
