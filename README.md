# Textract Results

Archived on Zenodo: [https://doi.org/10.5281/zenodo.25729323](https://doi.org/10.5281/zenodo.25729323) (release v1.0.0).

Code and data for *Evaluation of automated table extraction for historical infectious-disease surveillance data* (Eden Ofek Nalian, Steven C. Walker, and David J. D. Earn). The paper evaluates Amazon Textract on 156 weekly notifiable-disease tables from 1956–1958, selected from the Canadian Disease Incidence Dataset (CANDID), by comparing the extracted tables with an independent manual transcription.

All numerical results, tables, and data figures in the revised paper can be reproduced from the files in this repository without running Textract again.

## Repository layout

```
Textract_Results/
├── data/
│   ├── pdfs/{1956,1957,1958}/            Scanned weekly tables (input to Textract)
│   ├── source_xlsx/                      Manual transcription, Excel workbooks
│   ├── manual/{1956,1957,1958}/          Manual transcription, one CSV per week
│   ├── textract_raw/{1956,1957,1958}/    Textract output, one CSV per week, as written by the extraction script
│   ├── corrections/scan_checks.csv       Values read from the scans (used for version C)
│   ├── timeseries/rebuilt/               Weekly national series and checks   <- current
│   └── analysis_intermediates/rebuilt/   Results behind the tables and figures <- current
├── extraction/                           Textract extraction; Excel -> CSV for the manual data
├── postprocessing/                       Table reading, series building, cell agreement
├── analysis/                             Epidemiological comparisons and figures
├── tests/test_rebuild.py                 Checks on the rebuilt outputs
├── figures/revised/                      Data figures of the revised paper
├── requirements.txt                      Python package versions
├── R_sessionInfo.txt                     R version and packages
└── LICENSE                               MIT License (code)
```

Files not listed here belong to the analysis of the first submission and are superseded (see [Superseded files](#superseded-files)).

## Requirements

- Python 3.12.10 with the packages in `requirements.txt` (`pip install -r requirements.txt`).
- R 4.5.1 with `epigrowthfit` 0.15.5 (`install.packages("epigrowthfit")`). The full session is in `R_sessionInfo.txt`.
- AWS credentials only if you want to run Textract again (step 0).


## Reproducing the results

Run from the repository root, in this order. Each step reads the outputs of the previous ones.

```bash
python postprocessing/build_timeseries.py    # 1. weekly national series, versions A and C, row-sum checks
python postprocessing/cell_agreement.py      # 2. cell-by-cell agreement, all 156 tables
python postprocessing/agreement_by_unit.py   # 3. agreement for national and provincial counts
Rscript analysis/epi_comparison.R            # 4. peaks, growth rates (one rate for both windows), cross-correlations
Rscript analysis/growth_by_window.R          # 5. growth rate for each window separately
python analysis/revised_figures.py           # 6. Figs 2, 3, 5, 7-15
python -m pytest tests/test_rebuild.py       # 7. checks (7 tests)
```

Running these on a fresh clone reproduces all results in `data/timeseries/rebuilt/`, `data/analysis_intermediates/rebuilt/`, and `figures/revised/`. Very small differences in the growth-rate estimates, line endings, and image files can occur between computers and software versions.

**Data versions.** *Manual* is the manual reference transcription. *Version A* is the Textract output after the scripted processing in `postprocessing/textract_tables.py`, with no human correction. *Version C* is version A with the national totals listed in `data/corrections/scan_checks.csv` replaced by the values read from the scans. Each row of that file gives the scan value and the reason. 

### Step 0 (optional): extraction

```bash
python extraction/AWS_Python_Table_Extraction.py data/pdfs/1956 <output_dir>
python extraction/xlsx_to_csvs.py data/source_xlsx/<workbook>.xlsx <output_dir>   # manual data, Excel -> CSV
```

The extraction script calls the synchronous `AnalyzeDocument` operation with `FeatureTypes=['TABLES']`, one page per file, and writes one CSV of cell text and one of confidence scores per page.

## Where each table and figure comes from

Numbering follows the revised paper.

| Item | Script | Data file |
|---|---|---|
| Table 1 (agreement by stage and year) | `cell_agreement.py` | `analysis_intermediates/rebuilt/agreement_by_year.csv` |
| Table 2 (Levenshtein distances) | `cell_agreement.py` | `analysis_intermediates/rebuilt/levenshtein_distribution.csv` |
| Table 3 (cross-correlation summary) | `epi_comparison.R` | `analysis_intermediates/rebuilt/ccf_summary.csv` |
| Tables 4 and 5 (peaks and growth rates) | `epi_comparison.R` | `analysis_intermediates/rebuilt/peaks_and_growth.csv` |
| S1–S3 Table (cross-correlation at each lag) | `epi_comparison.R` | `analysis_intermediates/rebuilt/ccf_per_lag.csv` |
| S4 Table (35 national totals checked against the scans) | `build_timeseries.py` | `timeseries/rebuilt/disagreements.csv`, `corrections/scan_checks.csv` |
| S5 Table (national and provincial counts) | `agreement_by_unit.py` | `analysis_intermediates/rebuilt/agreement_by_unit.csv` |
| S6 Table (growth rate for each window) | `growth_by_window.R` | `analysis_intermediates/rebuilt/growth_by_window.csv` |
| Figs 2 and 3 (Levenshtein distances) | `revised_figures.py` | `analysis_intermediates/rebuilt/mismatches.csv` |
| Figs 5 and 7 (row-sum checks) | `revised_figures.py` | `timeseries/rebuilt/row_sums.csv` |
| Figs 8, 10, 12 (weekly series) | `revised_figures.py` | `timeseries/rebuilt/manual.csv`, `textract_automated.csv`, `textract_corrected.csv` |
| Figs 9, 11, 13 (cross-correlations) | `revised_figures.py` | `analysis_intermediates/rebuilt/ccf_per_lag.csv` |
| Figs 14 and 15 (growth-rate fits) | `revised_figures.py` | the three series and `peaks_and_growth.csv` |
| Figs 1, 4, 6 | not produced by code | images of the scans `data/pdfs/1956/cdi_ca_1956_wk_prov_dbs_Part1.pdf` (Fig 1) and `..._Part9.pdf` (Figs 4 and 6) |

Other numbers in the text come from `timeseries/rebuilt/row_sums.csv` (row-sum checks), `timeseries/rebuilt/values_flagged.csv` (checks that do not use the manual data), and `analysis_intermediates/rebuilt/agreement_by_table.csv` (agreement for each table).

## Extraction details

- **Service and operation:** Amazon Textract, synchronous `AnalyzeDocument` with table detection.
- **Region:** US East (N. Virginia), us-east-1.
- **When:** the AWS invoices show Textract use in August, September, and December 2025 and January 2026. The date of each extraction run was not recorded.
- **Account settings:** not recorded.
- **Raw JSON responses were not saved.** The files in `data/textract_raw/` are the CSVs written directly from those responses, before any post-processing. Running Textract again may not give the same output, because Amazon can change the service.
- The files in `data/textract_raw/` were written by an earlier version of the extraction script that did not put quotation marks around cell text, so disease names containing a comma were split into two cells. The current script writes standard CSV. The analysis repairs the split names in the existing files (`repair_labels` in `postprocessing/textract_tables.py`).

## Errors corrected during revision

While revising the paper we found and corrected errors in our own processing. All results were recomputed.

- **Split disease names.** The extraction script split names containing a comma (such as "Influenza, epidemic") into two cells, shifting the rest of the row one column to the right. These are now rejoined.
- **Row matching.** Rows were matched by their position in the file. They are now matched by disease name or printed row number.
- **Week alignment.** In 1958 the first file is a cover page, so file numbers are one more than week numbers. Manual files for weeks 4–8 of 1957 were out of order. Both are now handled, so every series has one value for each of the 156 weeks.
- **Excluded cells.** The first analysis compared only the cells where the two tables overlapped. Every table is now scored on the same 28 rows × 36 columns, and a row that Textract did not return counts as 36 disagreements.
- **Manual corrections.** Some earlier hand corrections were wrong. Every disagreement in the national totals for the four diseases was checked against the scans and recorded in `data/corrections/scan_checks.csv`.

## Superseded files

These files produced the results of the first submission. They are kept for the record but **should not be used**. They contain the errors listed above.

- `data/timeseries/measles_chickenpox/`, `data/timeseries/meningitis_measles/`, `data/timeseries/chickenpox_mumps/` (replaced by `data/timeseries/rebuilt/`)
- `data/manual_cleaned/`, `data/textract_cleaned/`, and the CSV files directly in `data/analysis_intermediates/` (replaced by `data/analysis_intermediates/rebuilt/`)
- `postprocessing/Cleaning_fixed.ipynb`, `postprocessing/combine.ipynb`, `postprocessing/combine_disease.py`, `agreement.py`
- `analysis/boxplots.R`, `analysis/ccf_summary.py`, `analysis/cross_correlation.R`, `analysis/growthrates.R`, `analysis/plot_levenshtein.py`, `analysis/row_sum_check.py`, `analysis/timeseries_plots.py`
- The PNG files directly in `figures/`, and `figures/figures_tiff/`, `figures/screenshots/` (replaced by `figures/revised/`)

## Licence

The code in this repository is released under the MIT License (see LICENSE). The scanned tables and manually entered data come from the Canadian Disease Incidence Dataset (CANDID) and are shared under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Please cite Earn et al. (2025), https://doi.org/10.1371/journal.pgph.0005550, when using them.

## Acknowledgements

Source data: weekly notifiable-disease tables published by the Dominion Bureau of Statistics, 1956–1958, from the Canadian Disease Incidence Dataset (CANDID). The manual transcription was made by McMaster University's Theoretical Biology group.
