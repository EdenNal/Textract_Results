"""Run from the repo root after all the rebuild scripts: python -m pytest tests/test_rebuild.py"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "postprocessing"))
from textract_tables import repair_labels  # noqa: E402


def series(name):
    path = ROOT / "data/timeseries/rebuilt" / name
    return {int(r["Row"]): r for r in csv.DictReader(open(path, encoding="utf-8"))}


def test_labels():
    assert repair_labels(["7", "Influenza", " epidemic", "84"]) == ["7", "Influenza, epidemic", "84"]
    assert repair_labels(["17", 'Tuberculosis: "4', '6"', "90"]) == ["17", 'Tuberculosis: "4,6"', "90"]
    assert repair_labels(["1", "Chickenpox", "1,224", "5"]) == ["1", "Chickenpox", "1,224", "5"]


def test_every_week_present():
    for f in ("manual.csv", "textract_automated.csv", "textract_corrected.csv"):
        assert sorted(series(f)) == list(range(1, 157))


def test_calendar_order_1957():
    # Printed dates: week ending 26 January 1957 = 1,025 cases; 2 February = 871.
    for f in ("manual.csv", "textract_automated.csv"):
        s = series(f)
        assert s[56]["Chickenpox"] == "1025" and s[57]["Chickenpox"] == "871"


def test_no_position_errors():
    a = series("textract_automated.csv")
    assert a[59]["Chickenpox"] == "1104"  # the old series had 10 (the Diphtheria row)
    assert a[60]["Measles"] == "1625"     # table printed in French


# Expected results as of 24 December 2026. If the human scan check changes a value,
# rerun everything and update these on purpose. Never change code just to make them pass.
def table(path):
    return list(csv.DictReader(open(ROOT / path, encoding="utf-8")))


def test_expected_agreement():
    a = {(r["period"], r["cells"]): r for r in table("data/analysis_intermediates/rebuilt/agreement_by_year.csv")}
    want = {"1956": ("26799", "94.0"), "1957": ("25247", "95.5"), "1958": ("24606", "88.3"), "1956-1958": ("76652", "92.6")}
    for period, (n, pct) in want.items():
        r = a[period, "numeric in reference"]
        assert (r["n"], r["stage2_exact_position"]) == (n, pct)


def test_expected_series():
    assert len(table("data/timeseries/rebuilt/disagreements.csv")) == 35
    a, c = series("textract_automated.csv"), series("textract_corrected.csv")
    names = ("Chickenpox", "Measles", "Meningitis", "Mumps")
    changed = {d: sum(a[k][d] != c[k][d] for k in a) for d in names}
    assert changed == {"Chickenpox": 6, "Measles": 8, "Meningitis": 9, "Mumps": 7}
    assert len(table("data/timeseries/rebuilt/values_flagged.csv")) == 171


def test_expected_epidemiology():
    rms = {(r["pair"], r["version"]): round(float(r["rms"]), 4) for r in table("data/analysis_intermediates/rebuilt/ccf_summary.csv")}
    assert rms == {("Measles vs Chickenpox", "A"): 0.0129, ("Measles vs Chickenpox", "C"): 0.0004,
                   ("Measles vs Meningitis", "A"): 0.0722, ("Measles vs Meningitis", "C"): 0.0064,
                   ("Chickenpox vs Mumps", "A"): 0.0139, ("Chickenpox vs Mumps", "C"): 0.0003}
    g = {(r["disease"], r["window"], r["version"]): r for r in table("data/analysis_intermediates/rebuilt/peaks_and_growth.csv")}
    for v in ("Manual", "A", "C"):
        assert [g["Measles", w, v]["peak_week"] for w in "12"] == ["64", "126"]
        assert [g["Chickenpox", w, v]["peak_week"] for w in "12"] == ["63", "114"]
    assert [round(float(g["Measles", "1", v]["r"]), 3) for v in ("Manual", "A", "C")] == [0.137, 0.138, 0.137]
    assert [round(float(g["Chickenpox", "1", v]["r"]), 3) for v in ("Manual", "A", "C")] == [0.144, 0.147, 0.144]
