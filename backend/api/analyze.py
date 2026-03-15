from fastapi import APIRouter, Request
from models.schemas import AnalyzeSchemaRequest
from services.llm import generate_recommended_questions

router = APIRouter()


@router.post("/analyze-schema")
async def analyze_schema(request: AnalyzeSchemaRequest, req: Request):
    """Analyze dataset schema and generate recommended questions."""
    api_key = req.headers.get("x-api-key")
    try:
        questions = generate_recommended_questions(request.schema_info, api_key)
        return {
            "recommended_questions": questions,
            "success": True
        }
    except Exception as e:
        return {
            "error": f"Failed to analyze schema: {str(e)}",
            "recommended_questions": [],
            "success": False
        }
