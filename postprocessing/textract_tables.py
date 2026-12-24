"""Shared helpers: read raw weekly tables, repair split labels, match files to weeks, find rows.

Nothing here reads the manual data to decide how to process the Textract data.
"""
import csv
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
WEEKS = [(y, w) for y in (1956, 1957, 1958) for w in range(1, 53)]  # series row = index + 1
DISEASES = {  # name: (printed row number, label pattern)
    "Chickenpox": ("1", r"chick"),
    "Measles": ("8", r"^measles"),
    "Meningitis": ("9", r"mening"),
    "Mumps": ("10", r"mumps"),
}
# After dropping the row-number and label columns: 0 = Canada report week,
# 6, 9, ..., 33 = report week for each of the ten provinces.
PROVINCE_COLS = list(range(6, 34, 3))


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        return list(csv.reader(f))


def textract_path(year, week):
    if year == 1956:
        return DATA / f"textract_raw/1956/cdi_ca_1956_wk_prov_dbs_Part{week}_tables.csv"
    # 1958week_0001 is a folder cover, so 1958 file numbers are week + 1.
    n = week + 1 if year == 1958 else week
    return DATA / f"textract_raw/{year}/{year}week_{n:04d}_tables.csv"


def manual_path(year, week):
    if year == 1956:
        return DATA / f"manual/1956/cdi_ca_1956_wk_prov_dbs_Part{week}.csv"
    # The printed dates show that manual 1957 files 4-8 are out of order:
    # file 8 is the week ending 26 January (week 4); files 4-7 are weeks 5-8.
    n = week
    if year == 1957 and 4 <= week <= 8:
        n = 8 if week == 4 else week - 1
    hits = list((DATA / f"manual/{year}").glob(f"*__{n:04d}__*.csv"))
    if len(hits) != 1:
        raise FileNotFoundError(f"manual {year} file {n}: {hits}")
    return hits[0]


def repair_labels(row):
    """Rejoin a disease label that the extraction script split at a comma.

    The script joined cells with commas but did not quote text, so
    'Influenza, epidemic' became two cells and moved the rest of the row right.
    """
    r = list(row)
    while len(r) > 2 and re.match(r"^ [A-Za-z]", r[2]) and re.search(r"[A-Za-z]", r[1]):
        r = [r[0], r[1] + "," + r[2]] + r[3:]
    if len(r) > 2 and re.search(r'"\d$', r[1]) and re.match(r'^\d"', r[2]):  # Tuberculosis: "4,6"
        r = [r[0], r[1] + "," + r[2]] + r[3:]
    return r


def body(rows):
    """Drop everything above the row printed as number 1."""
    start = next((i for i, r in enumerate(rows) if r and r[0].strip() == "1"), 0)
    return rows[start:]


def load(source, year, week, repair=True):
    if source == "manual":
        return body(read_csv(manual_path(year, week)))
    rows = read_csv(textract_path(year, week))
    return body([repair_labels(r) for r in rows] if repair else rows)


def to_count(s):
    """'1,234' -> 1234, '-' -> 0 (no cases), anything else -> None (missing)."""
    s = re.sub(r"[\s,]", "", s)
    if re.fullmatch(r"\d+", s):
        return int(s)
    return 0 if s in ("-", "\u2014", "\u2013") else None


def find_disease(rows, disease):
    """Return (values, printed row number, how found). Label first, then printed row number."""
    number, pattern = DISEASES[disease]
    hits = [r for r in rows if len(r) > 3 and re.search(pattern, r[1].strip().lower())]
    if len(hits) == 1:
        return hits[0][2:], hits[0][0].strip(), "label"
    hits = [r for r in rows if len(r) > 3 and r[0].strip() == number]
    if len(hits) == 1:
        return hits[0][2:], number, "number"
    return None, None, "not found"


def national_total(source, year, week, disease):
    """Return dict with the national report-week total and the sum of the provinces."""
    values, number, how = find_disease(load(source, year, week), disease)
    if values is None:
        return {"total": None, "province_sum": None, "number": None, "how": how}
    prov = [to_count(values[c]) for c in PROVINCE_COLS if c < len(values)]
    return {"total": to_count(values[0]), "province_sum": sum(p for p in prov if p is not None),
            "number": number, "how": how}
