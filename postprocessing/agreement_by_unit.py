"""Exact-position agreement for national and provincial counts, by year (numeric cells in the reference).

Run after cell_agreement.py: python postprocessing/agreement_by_unit.py
Output: data/analysis_intermediates/rebuilt/agreement_by_unit.csv
"""
import collections
import csv

from cell_agreement import OUT, numeric, rows_by_number, write
from textract_tables import WEEKS, load

UNITS = ["National, report week", "National, other columns", "Provincial, report week", "Provincial, other columns"]


def unit(j):
    """Data column 0 is the national report week; 6, 9, ..., 33 are the provinces' report weeks."""
    if j < 6:
        return UNITS[0] if j == 0 else UNITS[1]
    return UNITS[2] if (j - 6) % 3 == 0 else UNITS[3]


def main():
    with open(OUT / "mismatches.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    wrong = {(int(r["row"]), int(r["table_row"]), int(r["data_column"])) for r in rows}
    n, ok = collections.Counter(), collections.Counter()
    for i, (y, w) in enumerate(WEEKS):
        for k, cells in rows_by_number(load("manual", y, w)).items():
            for j, value in enumerate(cells):
                if numeric(value):
                    for period in (y, "All"):
                        n[unit(j), period] += 1
                        ok[unit(j), period] += (i + 1, k, j + 1) not in wrong
    periods = [1956, 1957, 1958, "All"]
    out = [[u, n[u, "All"]] + [round(100 * ok[u, p] / n[u, p], 1) for p in periods] for u in UNITS]
    write("agreement_by_unit.csv", ["unit", "cells"] + [str(p) for p in periods], out)
    for r in out:
        print(r)
    d = [int(r["textract"]) - int(r["reference"]) for r in rows if numeric(r["textract"]) and numeric(r["reference"])]
    print("numeric in both:", len(d), "| Textract higher:", sum(x > 0 for x in d), "| lower:", sum(x < 0 for x in d))


if __name__ == "__main__":
    main()
