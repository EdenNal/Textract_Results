"""Cell-by-cell agreement with the manual reference, all three years.

Fixed cell set: 28 printed rows x 36 data columns x 52 weeks = 52,416 cells per year.
Row-number and label columns are not scored. Rows are matched by printed row
number. A row Textract did not return counts as 36 disagreements, not as excluded.

Stages: 0 raw text; 1 + spaces and thousands commas ignored; 2 + split labels
rejoined and placeholder marks standardized (MAIN, exact position);
3 + next column to the right also accepted (content only).

Outputs (data/analysis_intermediates/rebuilt/): agreement_by_year.csv,
agreement_by_table.csv, mismatches.csv, levenshtein_distribution.csv
Usage: python postprocessing/cell_agreement.py
"""
import collections
import csv
import re
import statistics

from textract_tables import DATA, WEEKS, load

OUT = DATA / "analysis_intermediates" / "rebuilt"
NCOL = 36
GONE = "<row not found>"


def rows_by_number(rows):
    found = collections.defaultdict(list)
    for r in rows:
        k = r[0].strip() if r else ""
        if k.isdigit() and 1 <= int(k) <= 28:
            cells = r[2:2 + NCOL]
            found[int(k)].append(cells + [""] * (NCOL - len(cells)))
    return {k: v[0] for k, v in found.items() if len(v) == 1}


def squash(s):
    return re.sub(r"[\s,]", "", s)


def standard(s):
    s = squash(s).replace("\u2026", "...")
    if re.fullmatch(r"[.\u00b7:]{2,}", s):
        return ".."
    return "-" if s in ("-", "\u2014", "\u2013", "_") else s


def numeric(s):
    return re.fullmatch(r"\d+", squash(s)) is not None


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def write(name, header, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    count = collections.defaultdict(lambda: [0] * 5)
    by_table, mismatches = [], []
    empty = [GONE] * NCOL
    for i, (y, w) in enumerate(WEEKS):
        raw = rows_by_number(load("textract", y, w, repair=False))
        fixed = rows_by_number(load("textract", y, w))
        ref = rows_by_number(load("manual", y, w))
        assert len(ref) == 28, (y, w, len(ref))
        n = ok = 0
        for k in range(1, 29):
            a, b, m = raw.get(k, empty), fixed.get(k, empty), ref[k]
            for j in range(NCOL):
                exact = standard(b[j]) == standard(m[j])
                shifted = exact or (j + 1 < NCOL and standard(b[j + 1]) == standard(m[j]))
                hits = (a[j] == m[j], squash(a[j]) == squash(m[j]), exact, shifted)
                for cells, use in (("all", True), ("numeric in reference", numeric(m[j])),
                                   ("numeric in both", numeric(m[j]) and numeric(b[j]))):
                    if use:
                        for period in (y, "1957-1958" if y > 1956 else None, "1956-1958"):
                            if period:
                                c = count[period, cells]
                                c[0] += 1
                                for s in range(4):
                                    c[s + 1] += hits[s]
                if numeric(m[j]):
                    n += 1
                    ok += exact
                if not exact:
                    found = k in fixed
                    t = standard(b[j]) if found else ""
                    r = standard(m[j])
                    mismatches.append([i + 1, y, w, k, j + 1, "yes" if found else "no", t, r,
                                       levenshtein(t, r) if found else ""])
        by_table.append([i + 1, y, w, n, ok, round(100 * ok / n, 1)])
    write("agreement_by_year.csv", ["period", "cells", "n", "stage0", "stage1", "stage2_exact_position", "stage3_content_only"],
          [[p, c, v[0]] + [round(100 * x / v[0], 1) for x in v[1:]] for (p, c), v in count.items()])
    write("agreement_by_table.csv", ["row", "year", "week", "numeric_cells", "exact", "percent"], by_table)
    write("mismatches.csv", ["row", "year", "week", "table_row", "data_column", "row_found", "textract", "reference", "levenshtein"], mismatches)
    d = collections.Counter(m[8] for m in mismatches if m[5] == "yes")
    write("levenshtein_distribution.csv", ["distance", "count", "percent"],
          [[k, v, round(100 * v / sum(d.values()), 2)] for k, v in sorted(d.items())])
    for (p, c), v in count.items():
        print(p, "|", c, "| n =", v[0], [round(100 * x / v[0], 1) for x in v[1:]])
    num = [abs(int(m[6]) - int(m[7])) for m in mismatches if numeric(m[6]) and numeric(m[7])]
    print("mismatches:", len(mismatches), "| in rows not found:", sum(m[5] == "no" for m in mismatches),
          "| mean distance:", round(sum(k * v for k, v in d.items()) / sum(d.values()), 2))
    print("reference is a placeholder:", sum(m[5] == "yes" and m[7] in ("..", "-") for m in mismatches),
          "| numeric in both:", len(num), "median difference", statistics.median(num))
    print("tables under 70%:", [(t[1], t[2], t[5]) for t in by_table if t[5] < 70])


if __name__ == "__main__":
    main()
