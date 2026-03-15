from pydantic import BaseModel
from typing import Optional


class ColumnInfo(BaseModel):
    name: str
    dtype: str
    missing_count: int
    sample_values: list


class DatasetSchema(BaseModel):
    filename: str
    row_count: int
    column_count: int
    columns: list[ColumnInfo]
    sample_rows: list[dict]


class QueryRequest(BaseModel):
    query: str
    schema_info: dict
    dataset_id: str
    conversation_context: Optional[list[dict]] = None


class InsightsRequest(BaseModel):
    query: str
    chart_configs: list[dict]
    data_summary: dict
    schema_info: dict


class ChartConfig(BaseModel):
    chart_type: str
    title: str
    x_axis: str
    y_axis: str
    aggregation: Optional[str] = "sum"
    group_by: Optional[str] = None
    reasoning: Optional[str] = None
    data: Optional[list[dict]] = None


class QueryResponse(BaseModel):
    charts: list[dict]
    insights: dict
    follow_up_questions: list[str]
    error: Optional[str] = None


class AnalyzeSchemaRequest(BaseModel):
    schema_info: dict
    dataset_id: str
