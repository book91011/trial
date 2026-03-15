from fastapi import APIRouter, Request
from models.schemas import InsightsRequest
from services.llm import generate_insights_from_data

router = APIRouter()


@router.post("/generate-insights")
async def generate_insights(request: InsightsRequest, req: Request):
    """Generate detailed insights for a specific chart/analysis."""
    api_key = req.headers.get("x-api-key")
    try:
        insights = generate_insights_from_data(
            query=request.query,
            chart_configs=request.chart_configs,
            data_summary=request.data_summary,
            schema_info=request.schema_info,
            api_key=api_key
        )
        return {
            "insights": insights,
            "success": True
        }
    except Exception as e:
        return {
            "error": f"Failed to generate insights: {str(e)}",
            "insights": {},
            "success": False
        }
