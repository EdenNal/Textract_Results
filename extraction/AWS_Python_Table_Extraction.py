"""
Extract tables from PDF documents using AWS Textract.

Reads PDFs (or images) from an input folder, calls Textract's AnalyzeDocument
with the TABLES feature, and writes two CSVs per input file:
  <name>_tables.csv       -- cell contents
  <name>_confidences.csv  -- corresponding Textract confidence scores

Usage:
    python AWS_Python_Table_Extraction.py <input_dir> <output_dir>

Example (run from repo root):
    python extraction/AWS_Python_Table_Extraction.py \\
        data/pdfs/1956 data/textract_raw/1956

Requires:
    pip install boto3
    AWS credentials configured via `aws configure` or environment variables.
"""

import csv
import os
import argparse
import boto3


# ------------ Textract helpers ------------

def extract_text(cell_block, blocks_map):
    """Concatenate WORDs and mark selected checkboxes as 'X'."""
    parts = []
    for rel in cell_block.get('Relationships', []):
        if rel['Type'] != 'CHILD':
            continue
        for child_id in rel['Ids']:
            b = blocks_map[child_id]
            bt = b.get('BlockType')
            if bt == 'WORD':
                # No quoting here: csv.writer quotes cells that contain commas.
                parts.append(b.get('Text', ''))
            elif bt == 'SELECTION_ELEMENT' and b.get('SelectionStatus') == 'SELECTED':
                parts.append('X')
    return ' '.join(p for p in parts if p).strip()


def get_rows_and_confidence(table_result, blocks_map):
    """Build parallel maps: rows[r][c] -> text, conf[r][c] -> confidence."""
    rows, conf = {}, {}
    for rel in table_result.get('Relationships', []):
        if rel['Type'] != 'CHILD':
            continue
        for child_id in rel['Ids']:
            cell = blocks_map[child_id]
            if cell.get('BlockType') != 'CELL':
                continue
            r = cell['RowIndex']
            c = cell['ColumnIndex']
            rows.setdefault(r, {})
            conf.setdefault(r, {})
            rows[r][c] = extract_text(cell, blocks_map)
            conf[r][c] = cell.get('Confidence')
    return rows, conf


def analyze_tables(file_path, region='us-east-1'):
    """Run Textract (TABLES) and return its TABLE blocks plus a full blocks map."""
    with open(file_path, 'rb') as f:
        content = f.read()
    client = boto3.client('textract', region_name=region)
    resp = client.analyze_document(
        Document={'Bytes': bytearray(content)},
        FeatureTypes=['TABLES'],
    )
    blocks = resp.get('Blocks', [])
    blocks_map = {b['Id']: b for b in blocks}
    table_blocks = [b for b in blocks if b.get('BlockType') == 'TABLE']
    return table_blocks, blocks_map


# ------------ CSV builders ------------

def build_rows_for_table(table_block, blocks_map, table_index):
    """Return (text_rows, confidence_rows) for one detected table, as lists of cells."""
    rows_map, conf_map = get_rows_and_confidence(table_block, blocks_map)
    header = [f"Table: Table_{table_index}"]
    if not rows_map:
        return [header], [header]

    row_indices = sorted(rows_map.keys())
    col_indices = sorted({c for r in row_indices for c in rows_map[r]})

    text_rows, conf_rows = [header], [header]
    for r in row_indices:
        text_rows.append([rows_map.get(r, {}).get(c, "") for c in col_indices])
        scores = []
        for c in col_indices:
            v = conf_map.get(r, {}).get(c, "")
            scores.append(f"{v:.2f}" if isinstance(v, (int, float)) else "")
        conf_rows.append(scores)

    return text_rows, conf_rows


def build_all_rows(file_path):
    """Run Textract on one file and return its combined (table_rows, confidence_rows)."""
    table_blocks, blocks_map = analyze_tables(file_path)
    if not table_blocks:
        return [["NO TABLE FOUND"]], [["NO TABLE FOUND"]]

    text_rows, conf_rows = [], []
    for i, tbl in enumerate(table_blocks, 1):
        t, c = build_rows_for_table(tbl, blocks_map, i)
        text_rows.extend(t)
        conf_rows.extend(c)
    return text_rows, conf_rows


# ------------ Writer ------------

def write_csv(path, rows):
    """Write rows with csv.writer, so cells containing commas or quotes are quoted.

    The old version joined cells with bare commas, so a label such as
    'Influenza, epidemic' was read back as two cells.
    """
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, lineterminator="\r\n").writerows(
            r for r in rows if any(cell.strip() for cell in r))


# ------------ Main ------------

def main(input_dir, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    valid_exts = ('.pdf', '.png', '.jpg', '.jpeg', '.tif', '.tiff')
    files = sorted(f for f in os.listdir(input_dir) if f.lower().endswith(valid_exts))
    if not files:
        raise FileNotFoundError(f"No supported files found in {input_dir}")

    for fname in files:
        in_path = os.path.join(input_dir, fname)
        table_rows, conf_rows = build_all_rows(in_path)
        base = os.path.splitext(fname)[0]
        write_csv(os.path.join(output_dir, f"{base}_tables.csv"), table_rows)
        write_csv(os.path.join(output_dir, f"{base}_confidences.csv"), conf_rows)
        print(f"Processed {fname}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Extract tables from PDFs using AWS Textract."
    )
    parser.add_argument("input_dir", help="Directory of input PDF files.")
    parser.add_argument("output_dir", help="Directory to write extracted CSVs.")
    args = parser.parse_args()
    main(args.input_dir, args.output_dir)
