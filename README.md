# Garnet recalculation (bulk)

`garnet_recalc.py` does the same calculation as the **Garnet** sheet of
`FeO_separation_sheet.xls`, but for every analysis in a file at once instead of
one at a time.

For each analysis it:

1. Normalizes the analysis to 8 cations, with all iron entered as FeO.
2. Calculates Fe³⁺ from charge balance. An ideal garnet has 24 positive charges
   for its 12 oxygens, so Fe³⁺ = 24 − (calculated cation charge).
3. Splits the measured FeO wt% into FeO and Fe2O3.
4. Writes the **Normalized Analysis** box (wt%, total, cations, total cations,
   total oxygens, X(Fe)) and a set of quality flags.

If an analysis has a measured Fe2O3 value above 0, it is normalized to 12
oxygens instead and Fe³⁺ is not recalculated, which is what the spreadsheet does.

---

## 1. One-time setup

You need **Python 3.8 or newer**.

**Check whether Python is installed.** Open a terminal (macOS: *Terminal*;
Windows: *Command Prompt* or *PowerShell*) and type:

```bash
python --version
```

If that fails, try `python3 --version` (macOS/Linux) or `py --version` (Windows).
Use whichever command works everywhere `python` appears below.
If none works, install Python from https://www.python.org/downloads/
(on Windows, tick **"Add Python to PATH"** during installation).

**Install the two packages the script needs** (run this from the
`garnet_recalc` folder):

```bash
python -m pip install -r requirements.txt
```

- `openpyxl` reads and writes `.xlsx` files.
- `xlrd` reads older `.xls` files.

**Check that everything works:**

```bash
python test_garnet_recalc.py
```

You should see fourteen lines ending in `ok`, then `OK`. These tests compare the
script's results with numbers calculated by the original spreadsheet.

---

## 2. Preparing your data

Use the same layout as the spreadsheet's Garnet sheet:

| Row | Column K (label, optional) | Column L, M, N, ... (one analysis per column) |
|---|---|---|
| 1 | | analysis name |
| 2 | SiO2 | wt% |
| 3 | TiO2 | wt% |
| 4 | Al2O3 | wt% |
| 5 | Cr2O3 | wt% |
| 6 | Fe2O3 | **0 or blank** unless Fe2O3 was actually measured |
| 7 | FeO | wt% (total iron as FeO) |
| 8 | MnO | wt% |
| 9 | MgO | wt% |
| 10 | CaO | wt% |

Rules:

- **The oxide order in rows 2–10 must be exactly as above.** If column K has
  labels, the script checks them and prints a `WARNING` when the order looks wrong.
- The file can be `.xls` or `.xlsx`. The script reads the sheet named `Garnet`
  if there is one, otherwise the first sheet.
- Empty columns are skipped. Blank oxide cells are treated as 0 and flagged.
- Text in an oxide cell (for example `n.d.`) stops the script with a message
  naming the cell. Replace it with a number or delete it.
- Anything outside rows 1–10 (for example old results) is ignored.

---

## 3. Running it

From the `garnet_recalc` folder:

```bash
python garnet_recalc.py path/to/your_data.xls
```

This writes a **new file**, `your_data_garnet_results.xlsx`, next to your input
file and prints a summary listing any flagged analyses.

**Your input file is never changed.** The script only reads it, and refuses to
save results over it even if you name it with `-o`. The new file contains a
*Garnet* results sheet and an *About* sheet; it does not copy the other sheets
of your original workbook.

If the results file already exists (for example, you ran the script twice), the
script asks `Replace it? [y/N]`. Type `y` and press Enter to replace it; anything
else stops without writing. Use `--overwrite` to skip the question.

Try it first on a copy of the original `FeO_separation_sheet.xls` (ask your
supervisor for it) and compare the results for the first analyses with the
values in the spreadsheet.

**Options** (add after the file name):

| Option | What it does |
|---|---|
| `-o results.xlsx` | Choose the output file name (must end in `.xlsx`). |
| `--overwrite` | Replace an existing results file without asking. |
| `--sheet "Sheet1"` | Read a different sheet. |
| `--first-column M` | First analysis is in a column other than L. |
| `--total-min 98 --total-max 102` | Change the total range used for the flag (default 98.5–101.5). |
| `--keep-negatives` | Keep negative values instead of setting them to 0. Use this only to reproduce the original spreadsheet exactly. |

`python garnet_recalc.py --help` lists all options.

> **Tip for file paths with spaces:** put the path in quotes, e.g.
> `python garnet_recalc.py "My Data/run 3.xlsx"`.
> You can also drag the file from Finder/Explorer into the terminal to paste its path.

---

## 4. Reading the output

The output workbook has a **Garnet** sheet laid out like the original, with one
column per analysis starting at column L:

| Rows | Contents |
|---|---|
| 1 | Analysis name (**red** = flagged, see below) |
| 2–10 | Your input, exactly as read (negative values shown as entered) |
| 14 | Analysis name |
| 15–23 | Normalized wt%: SiO2, TiO2, Al2O3, Cr2O3, **Fe2O3, FeO** (after the Fe split), MnO, MgO, CaO |
| 24 | **Total** wt% of the normalized analysis (higher than the input total when some Fe is Fe³⁺, because Fe2O3 carries extra oxygen) |
| 26–34 | Cations per 12 oxygens: Si, Ti, Al, Cr, Fe3, Fe2, Mn, Mg, Ca |
| 35 | Total cations (should be 8) |
| 36 | Total oxygens (should be 12) |
| 37 | X(Fe) = FeT / (FeT + Mg) |
| 38 | X(Fe) = Fe²⁺ / (Fe²⁺ + Mg) |
| 41–50 | Flags (below) |

A second sheet, **About**, records the settings used for that run.

### Flags (rows 41–50)

| Row | Flag | Meaning |
|---|---|---|
| 41 | input total wt% | Sum of rows 2–10 as entered (all Fe as FeO). |
| 42 | total check | `OK`, `LOW` or `HIGH` against the total range. **LOW/HIGH = red.** A very low total (e.g. ~53%) usually means the spot missed the garnet. |
| 43 | negatives set to 0 | Oxides that were negative and were replaced by 0. Small negatives (e.g. Cr2O3 −0.01) are normal near detection limits. |
| 44 | blank cells | Oxides left blank and treated as 0 (yellow). |
| 45 | Fe2O3 source | `charge balance` (calculated) or `measured`. |
| 46 | charge note | Cation charge is not 24 ± 0.05. Happens when there is too much positive charge even with all Fe as Fe²⁺, so Fe³⁺ is set to 0. |
| 47–49 | site notes | Cubic, octahedral or tetrahedral site total is more than 0.015 from ideal (3, 2, 3). Same wording and thresholds as the spreadsheet. |
| 50 | iron note | Calculated Fe³⁺ is larger than total Fe, so Fe²⁺ comes out negative. The analysis is not a valid garnet (**red**). |

**Flagged analyses are still calculated.** You decide whether to exclude them.

---

## 5. Differences from the original spreadsheet

- **Negative values are set to 0** by default. The spreadsheet carries them
  through. For analyses with no negative values the results are identical; for the
  others the difference is small (e.g. grt2, Cr2O3 = −0.01136: Si 2.93796 → 2.93770,
  Fe3 0.11826 → 0.11825 cations; Fe2O3 wt% unchanged to 10 decimals).
  `--keep-negatives` reproduces the spreadsheet exactly.
- **Measured Fe2O3:** the spreadsheet's normalized Fe2O3 cell (B36) shows the Fe³⁺
  *cation* number instead of the wt% when Fe2O3 is measured. This looks like a
  spreadsheet error; the script reports the measured wt% instead. This case only
  applies when row 6 has a value above 0.
- The atomic weights are copied exactly from the spreadsheet's *Periodic Table*
  sheet (e.g. Ti = 47.9, Ca = 40.08), so results match the spreadsheet. They are
  set near the top of `garnet_recalc.py`.

---

## 6. Troubleshooting

| Message | Fix |
|---|---|
| `python: command not found` / `'python' is not recognized` | Try `python3` or `py`. If none work, install Python (section 1). |
| `No module named openpyxl` / `needs the 'xlrd' package` | Run `python -m pip install -r requirements.txt`. |
| `Input file not found` | Check the path. Use quotes if it contains spaces. |
| `Cell X5 contains 'n.d.', which is not a number` | Replace that cell with a number or delete its contents. |
| `WARNING: Row 4: expected Al2O3 ...` | Your oxide rows are in a different order. Rearrange them to match section 2. |
| `PermissionError` when saving | The output file is open in Excel. Close it and run again. |
| `Output file already exists` | Answer `y` to replace it, add `--overwrite`, or pick another name with `-o`. |
| `The output file is the same as the input file` | You used `-o` with your data file's name. Choose a different name. |
| `The output file must end in .xlsx` | Change the `-o` name to end in `.xlsx`. |
| `No analyses found` | Data does not start in column L. Use `--first-column`. |

---

## Files

| File | Purpose |
|---|---|
| `garnet_recalc.py` | The program. |
| `test_garnet_recalc.py` | Tests against spreadsheet values. Run after any change. |
| `requirements.txt` | Packages to install. |
| `.gitignore` | Keeps spreadsheets (your data and results) out of git. |
