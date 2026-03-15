import pandas as pd
import numpy as np
import json
import os
import uuid

# In-memory dataset store (for demo purposes; production would use Redis/DB)
_datasets: dict[str, pd.DataFrame] = {}


def store_dataset(df: pd.DataFrame) -> str:
    """Store a DataFrame and return a unique dataset ID."""
    dataset_id = str(uuid.uuid4())
    _datasets[dataset_id] = df
    return dataset_id


def get_dataset(dataset_id: str) -> pd.DataFrame | None:
    """Retrieve a stored DataFrame by ID."""
    return _datasets.get(dataset_id)


def extract_schema(df: pd.DataFrame) -> dict:
    """Extract comprehensive schema information from a DataFrame."""
    columns = []
    for col in df.columns:
        dtype = str(df[col].dtype)
        missing = int(df[col].isna().sum())
        sample = df[col].dropna().head(5).tolist()
        # Convert numpy types to native Python types
        sample = [_convert_value(v) for v in sample]
        columns.append({
            "name": col,
            "dtype": dtype,
            "missing_count": missing,
            "sample_values": sample
        })

    sample_rows = json.loads(df.head(5).to_json(orient="records", default_handler=str))

    return {
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns": columns,
        "sample_rows": sample_rows
    }


def compute_data_summary(df: pd.DataFrame) -> dict:
    """Compute summary statistics for the dataset."""
    summary = {}
    for col in df.columns:
        col_summary = {"dtype": str(df[col].dtype)}
        if pd.api.types.is_numeric_dtype(df[col]):
            col_summary.update({
                "mean": _convert_value(df[col].mean()),
                "median": _convert_value(df[col].median()),
                "min": _convert_value(df[col].min()),
                "max": _convert_value(df[col].max()),
                "std": _convert_value(df[col].std()),
            })
        elif pd.api.types.is_string_dtype(df[col]) or pd.api.types.is_categorical_dtype(df[col]):
            top_values = df[col].value_counts().head(10).to_dict()
            col_summary["unique_count"] = int(df[col].nunique())
            col_summary["top_values"] = {str(k): int(v) for k, v in top_values.items()}
        summary[col] = col_summary
    return summary


def execute_chart_query(df: pd.DataFrame, chart_config: dict) -> list[dict]:
    """Execute a chart configuration against the DataFrame to produce chart data."""
    try:
        x_axis = chart_config.get("x_axis", "")
        y_axis = chart_config.get("y_axis", "")
        aggregation = chart_config.get("aggregation", "sum")
        group_by = chart_config.get("group_by")

        available_cols = list(df.columns)

        # Validate columns exist
        if x_axis not in available_cols:
            # Try case-insensitive match
            match = [c for c in available_cols if c.lower() == x_axis.lower()]
            if match:
                x_axis = match[0]
            else:
                return [{"error": f"Column '{x_axis}' not found", x_axis: "N/A", y_axis: 0}]

        if y_axis not in available_cols:
            match = [c for c in available_cols if c.lower() == y_axis.lower()]
            if match:
                y_axis = match[0]
            else:
                return [{"error": f"Column '{y_axis}' not found", x_axis: "N/A", y_axis: 0}]

        # Apply aggregation
        if pd.api.types.is_numeric_dtype(df[y_axis]):
            if group_by and group_by in available_cols:
                grouped = df.groupby([x_axis, group_by])[y_axis]
            else:
                grouped = df.groupby(x_axis)[y_axis]

            agg_map = {
                "sum": "sum",
                "mean": "mean",
                "count": "count",
                "max": "max",
                "min": "min",
                "median": "median"
            }
            agg_func = agg_map.get(aggregation, "sum")
            result = grouped.agg(agg_func).reset_index()
        else:
            # For non-numeric y_axis, use count
            result = df.groupby(x_axis)[y_axis].count().reset_index()
            result.columns = [x_axis, y_axis]

        # Limit to top 20 for readability
        if len(result) > 20:
            if pd.api.types.is_numeric_dtype(result[y_axis]):
                result = result.nlargest(20, y_axis)
            else:
                result = result.head(20)

        # Convert to JSON-safe dict
        data = json.loads(result.to_json(orient="records", default_handler=str))
        return data

    except Exception as e:
        return [{"error": str(e)}]


def detect_time_series(df: pd.DataFrame) -> tuple[str | None, str | None]:
    """Detect if dataset has time-series columns."""
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            # Find first numeric column for value
            for val_col in df.columns:
                if pd.api.types.is_numeric_dtype(df[val_col]) and val_col != col:
                    return col, val_col
        # Try parsing as date
        if df[col].dtype == "object":
            try:
                pd.to_datetime(df[col].head(10))
                for val_col in df.columns:
                    if pd.api.types.is_numeric_dtype(df[val_col]):
                        return col, val_col
            except (ValueError, TypeError):
                continue
    return None, None


def apply_filters(df: pd.DataFrame, filters: dict) -> pd.DataFrame:
    """Apply user-selected filters to the DataFrame."""
    filtered = df.copy()
    for col, value in filters.items():
        if col in filtered.columns:
            if isinstance(value, list):
                filtered = filtered[filtered[col].isin(value)]
            elif isinstance(value, dict):
                if "min" in value:
                    filtered = filtered[filtered[col] >= value["min"]]
                if "max" in value:
                    filtered = filtered[filtered[col] <= value["max"]]
            else:
                filtered = filtered[filtered[col] == value]
    return filtered


def get_filter_options(df: pd.DataFrame) -> list[dict]:
    """Generate available filter options from dataset columns."""
    filters = []
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            filters.append({
                "column": col,
                "type": "range",
                "min": _convert_value(df[col].min()),
                "max": _convert_value(df[col].max()),
            })
        elif pd.api.types.is_string_dtype(df[col]) or pd.api.types.is_categorical_dtype(df[col]):
            unique_vals = df[col].dropna().unique().tolist()
            if len(unique_vals) <= 50:  # Only categorical with reasonable cardinality
                filters.append({
                    "column": col,
                    "type": "select",
                    "options": [str(v) for v in unique_vals]
                })
    return filters


def _convert_value(val):
    """Convert numpy/pandas types to native Python."""
    if isinstance(val, (np.integer,)):
        return int(val)
    elif isinstance(val, (np.floating,)):
        return float(val) if not np.isnan(val) else None
    elif isinstance(val, (np.bool_,)):
        return bool(val)
    elif pd.isna(val):
        return None
    return val
