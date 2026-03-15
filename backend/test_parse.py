import os
import pandas as pd
import re
from io import StringIO
from dotenv import load_dotenv

load_dotenv()

def robust_csv_parse(path):
    print(f"Testing file: {path}")
    import csv
    from io import StringIO
    for enc in ['utf-8', 'ISO-8859-1', 'latin1', 'cp1252']:
        try:
            with open(path, 'r', encoding=enc) as f:
                text = f.read()
            text = text.replace('\x00', '')
            header_anchor = "Campaign_ID"
            if header_anchor not in text: continue
            
            start_idx = text.find(header_anchor)
            raw_data = text[start_idx:]
            lines = raw_data.splitlines()
            
            # Header
            header_line = lines[0]
            reader = csv.reader(StringIO(header_line))
            header_cols = next(reader)
            num_cols = len(header_cols)
            header_cols = [c.replace('"', '').strip() for c in header_cols]
            
            data_rows = []
            for i in range(1, min(100, len(lines))): # Test first 100 rows
                line = lines[i].strip()
                if not line: continue
                row_reader = csv.reader(StringIO(line))
                try:
                    row = next(row_reader)
                    if len(row) > num_cols: row = row[-num_cols:]
                    elif len(row) < num_cols: row = row + [None] * (num_cols - len(row))
                    row = [str(c).replace('"', '').strip() if c else None for c in row]
                    data_rows.append(row)
                except: continue
            
            df = pd.DataFrame(data_rows, columns=header_cols)
            print(f"Success! Columns: {len(df.columns)}, Rows: {len(df)}")
            print(f"Columns: {df.columns.tolist()}")
            return df
        except Exception as e:
            print(f"Fail {enc}: {e}")
    return None

file_path = 'c:/Users/gonap/Desktop/trail2/backend/uploads/data set 2.csv'
if os.path.exists(file_path):
    df = robust_csv_parse(file_path)
    if df is not None:
        print("First 5 rows:")
        print(df.head())
else:
    print("File not found.")

print(f"API Key in ENV: {os.getenv('GEMINI_API_KEY')[:8] if os.getenv('GEMINI_API_KEY') else 'MISSING'}")
