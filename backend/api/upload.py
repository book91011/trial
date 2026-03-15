import os
import pandas as pd
from fastapi import APIRouter, UploadFile, File
from services.data_processor import store_dataset, extract_schema, get_filter_options

router = APIRouter()

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload-dataset")
async def upload_dataset(file: UploadFile = File(...)):
    """Upload a CSV or Excel file and return its schema."""
    try:
        filename = file.filename or "unknown"
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

        if ext not in ("csv", "xlsx", "xls"):
            return {"error": "Unsupported file format. Please upload CSV or Excel files."}

        file_path = os.path.join(UPLOAD_DIR, filename)
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        # Parse the file
        if ext == "csv":
            def robust_csv_parse(path):
                import csv
                from io import StringIO
                
                for enc in ['utf-8', 'ISO-8859-1', 'latin1', 'cp1252']:
                    try:
                        with open(path, 'r', encoding=enc) as f:
                            text = f.read()
                        
                        # CLEANING: Remove binary nulls
                        text = text.replace('\x00', '')
                        
                        # Find the anchor
                        header_anchor = "Campaign_ID"
                        if header_anchor not in text:
                            header_anchor = next((x for x in ["campaign_id", "ID", "Campaign"] if x in text), None)
                        
                        if header_anchor:
                            start_idx = text.find(header_anchor)
                            raw_data = text[start_idx:]
                            
                            # Determine header columns
                            lines = raw_data.splitlines()
                            if not lines: continue
                            
                            # Use csv module to handle potential internal quotes correctly
                            # but we still use extreme caution
                            header_line = lines[0]
                            # Use csv reader to get expected count
                            reader = csv.reader(StringIO(header_line))
                            header_cols = next(reader)
                            num_cols = len(header_cols)
                            
                            # Clean and DEDUPLICATE the header names (remove quotes, junk)
                            header_cols = [c.replace('"', '').replace("'", "").strip() for c in header_cols]
                            
                            # Deduplicate
                            seen = {}
                            new_header = []
                            for c in header_cols:
                                if c in seen:
                                    seen[c] += 1
                                    new_header.append(f"{c}_{seen[c]}")
                                else:
                                    seen[c] = 0
                                    new_header.append(c)
                            header_cols = new_header
                            num_cols = len(header_cols)
                            
                            # Process data rows with alignment logic
                            data_rows = []
                            # We start from index 1 (after header)
                            for i in range(1, len(lines)):
                                line = lines[i].strip()
                                if not line: continue
                                
                                # Use csv reader for the line
                                row_reader = csv.reader(StringIO(line))
                                try:
                                    row = next(row_reader)
                                    # ALIGNMENT LOGIC: 
                                    # If row has more columns than header, take the LAST num_cols
                                    # This handles prepended metadata columns that shift data left
                                    if len(row) > num_cols:
                                        row = row[-num_cols:]
                                    elif len(row) < num_cols:
                                        # Pad with None if row is short
                                        row = row + [None] * (num_cols - len(row))
                                    
                                    # Clean each cell
                                    row = [str(cell).replace('"', '').strip() if cell is not None else None for cell in row]
                                    data_rows.append(row)
                                except StopIteration:
                                    continue
                            
                            df = pd.DataFrame(data_rows, columns=header_cols)
                            print(f"DEBUG: Alignment-Aware Parser success. Columns: {len(df.columns)}, Rows: {len(df)}")
                            return df, enc
                        
                        # Fallback
                        df = pd.read_csv(path, encoding=enc, on_bad_lines='skip')
                        return df, enc
                    except Exception as e:
                        print(f"DEBUG: Parsing attempt with {enc} failed: {e}")
                        continue
                return pd.read_csv(path, encoding='latin1', on_bad_lines='skip'), 'latin1'

            df, encoding = robust_csv_parse(file_path)
            
            # Clean column names
            import re
            df.columns = [re.sub(r'<[^>]*>', '', str(c)).strip().strip('"').strip() for c in df.columns]
            # Remove non-printable characters from column names
            df.columns = ["".join(ch for ch in str(c) if ch.isprintable()) for c in df.columns]

        else:
            df = pd.read_excel(file_path)

        # Final Cleanup: Remove completely Unnamed columns or columns with no data
        df = df.loc[:, ~df.columns.str.contains('^Unnamed', na=False)]
        df = df.replace({r'\r': ''}, regex=True) # Clean carriage returns from data cells
        
        # Drop rows that are completely empty
        df = df.dropna(how='all')

        # Reset index
        df = df.reset_index(drop=True)

        # Store dataset in memory
        dataset_id = store_dataset(df)

        # Extract schema
        schema = extract_schema(df)
        schema["filename"] = filename

        # Get filter options
        filters = get_filter_options(df)

        return {
            "dataset_id": dataset_id,
            "schema": schema,
            "filters": filters,
            "success": True
        }

    except Exception as e:
        return {"error": f"Failed to process file: {str(e)}", "success": False}
