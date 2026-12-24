"""Build the weekly national series by disease and calendar week.

Outputs (data/timeseries/rebuilt/):
  manual.csv               manual reference, calendar order, values unchanged
  textract_automated.csv   version A: Textract after scripted processing, no human correction
  textract_corrected.csv   version C: version A plus values in data/corrections/scan_checks.csv
  row_sums.csv             national total vs sum of provinces, both sources, all weeks
  disagreements.csv        every value where version A differs from the manual reference
  values_flagged.csv       values flagged for checking WITHOUT using the manual reference

Usage: python postprocessing/build_timeseries.py
"""
import collections
import csv
import re

from textract_tables import DATA, DISEASES, WEEKS, load, national_total, to_count

OUT = DATA / "timeseries" / "rebuilt"
CHECKS = DATA / "corrections" / "scan_checks.csv"


def label_values(year, week):
    """{label: (report week, previous week)} for the continuity check."""
    out = {}
    for r in load("textract", year, week):
        if len(r) < 5:
            continue
        key = re.sub(r"[^a-z]", "", r[1].lower().split(",")[0].split("(5)")[0])
        if len(key) >= 4:
            out[key] = None if key in out else (to_count(r[2]), to_count(r[3]))
    return {k: v for k, v in out.items() if v}


def flagged_tables():
    """Tables with missing, repeated or merged row numbers, or that disagree with the next week.

    Continuity: this week's 'report week' values should be close to the next
    table's 'previous week' values.
    """
    flagged = set()
    tables = [label_values(y, w) for y, w in WEEKS]
    for i, (y, w) in enumerate(WEEKS):
        n = collections.Counter(r[0].strip() for r in load("textract", y, w)[:40] if r)
        if any(n[str(k)] != 1 for k in range(1, 29)):
            flagged.add(i + 1)
    for i in range(len(WEEKS) - 1):
        close = total = 0
        for k, (report, _) in tables[i].items():
            previous = tables[i + 1].get(k, (None, None))[1]
            if report is not None and previous is not None and max(report, previous) >= 10:
                total += 1
                close += abs(report - previous) <= 0.25 * max(report, previous)
        if total < 5 or close / total < 0.5:
            flagged |= {i + 1, i + 2}
    return flagged


def write(name, header, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows([["" if v is None else v for v in r] for r in rows])


def main():
    info = {s: {(i + 1, d): national_total(s, y, w, d) for i, (y, w) in enumerate(WEEKS) for d in DISEASES}
            for s in ("textract", "manual")}
    auto = {k: v["total"] for k, v in info["textract"].items()}
    manual = {k: v["total"] for k, v in info["manual"].items()}

    corrected = dict(auto)
    if CHECKS.exists():
        for r in csv.DictReader(open(CHECKS, encoding="utf-8")):
            key = (int(r["row"]), r["disease"])
            corrected[key] = None if r["scan_value"] == "missing" else int(r["scan_value"])

    names = list(DISEASES)
    for fname, series in (("manual.csv", manual), ("textract_automated.csv", auto),
                          ("textract_corrected.csv", corrected)):
        write(fname, ["Row", "Year", "Week"] + names,
              [[i + 1, y, w] + [series[i + 1, d] for d in names] for i, (y, w) in enumerate(WEEKS)])

    write("row_sums.csv", ["source", "row", "year", "week", "disease", "total", "province_sum", "result"],
          [[s, r, *WEEKS[r - 1], d, v["total"], v["province_sum"],
            "missing" if v["total"] is None else "pass" if v["total"] == v["province_sum"] else "fail"]
           for s in info for (r, d), v in info[s].items()])

    diff = [(r, *WEEKS[r - 1], d, auto[r, d], manual[r, d], corrected[r, d])
            for r, d in sorted(auto) if auto[r, d] != manual[r, d]]
    write("disagreements.csv", ["row", "year", "week", "disease", "textract", "manual", "corrected"], diff)

    tables = flagged_tables()
    flags = []
    for (r, d), v in sorted(info["textract"].items()):
        why = [name for name, hit in (
            ("table", r in tables), ("missing", v["total"] is None),
            ("row sum", v["total"] is not None and v["total"] != v["province_sum"]),
            ("row number", v["number"] is not None and v["how"] == "label" and v["number"] != DISEASES[d][0]),
        ) if hit]
        if why:
            flags.append([r, *WEEKS[r - 1], d, v["total"], "; ".join(why)])
    write("values_flagged.csv", ["row", "year", "week", "disease", "textract", "reason"], flags)

    changed = [k for k in auto if auto[k] != corrected[k]]
    caught = {(f[0], f[3]) for f in flags}
    print(f"values: {len(auto)}; textract/manual disagreements: {len(diff)}; corrected: {len(changed)}")
    print("corrected by disease:", dict(collections.Counter(d for _, d in changed)))
    print("corrected by year:", dict(collections.Counter(WEEKS[r - 1][0] for r, _ in changed)))
    print(f"flagged without the manual data: {len(flags)}; of the corrected values, flagged: "
          f"{sum(k in caught for k in changed)}")


if __name__ == "__main__":
    main()
