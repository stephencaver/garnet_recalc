#!/usr/bin/env python3
"""
Garnet recalculation in bulk.

Reproduces the "Garnet" sheet of FeO_separation_sheet.xls for every analysis
in a file at once:
  1. Normalize the analysis to 8 cations (all Fe entered as FeO).
  2. Calculate Fe3+ from charge balance (ideal garnet = 24 positive charges
     per 12 oxygens).
  3. Split the FeO wt% into FeO and Fe2O3.
  4. Report the "Normalized Analysis" box: wt%, cations, totals, X(Fe),
     plus quality flags.

If a measured Fe2O3 value (> 0) is given, the analysis is normalized to
12 oxygens instead and Fe3+ is not recalculated (same as the spreadsheet).

Input layout (same as the spreadsheet, columns L onwards):
  row 1      analysis label
  rows 2-10  SiO2, TiO2, Al2O3, Cr2O3, Fe2O3, FeO, MnO, MgO, CaO (wt %)

Usage:
  python garnet_recalc.py my_data.xls
  python garnet_recalc.py my_data.xlsx -o results.xlsx
Run "python garnet_recalc.py --help" for all options.
"""

import argparse
import os
import sys

# --------------------------------------------------------------------------
# Constants. These are copied exactly from the spreadsheet's "Periodic Table"
# sheet so the results match the spreadsheet. Do not change them unless you
# deliberately want results that differ from the spreadsheet.
# --------------------------------------------------------------------------
O = 15.9994  # atomic weight of oxygen

# oxide: (molecular weight, cations per oxide, oxygens per oxide,
#         cation charge, cation label)
OXIDES = {
    "SiO2":  (28.0855 + 2 * O,      1, 2, 4, "Si"),
    "TiO2":  (47.9 + 2 * O,         1, 2, 4, "Ti"),
    "Al2O3": (2 * 26.98154 + 3 * O, 2, 3, 3, "Al"),
    "Cr2O3": (2 * 51.996 + 3 * O,   2, 3, 3, "Cr"),
    "Fe2O3": (2 * 55.847 + 3 * O,   2, 3, 3, "Fe3"),
    "FeO":   (55.847 + O,           1, 1, 2, "Fe2"),
    "MnO":   (54.938 + O,           1, 1, 2, "Mn"),
    "MgO":   (24.305 + O,           1, 1, 2, "Mg"),
    "CaO":   (40.08 + O,            1, 1, 2, "Ca"),
}
# Row order used in the input (rows 2-10) and the output.
ORDER = ["SiO2", "TiO2", "Al2O3", "Cr2O3", "Fe2O3", "FeO", "MnO", "MgO", "CaO"]

IDEAL_CATIONS = 8.0
IDEAL_OXYGENS = 12.0
IDEAL_CHARGE = 2 * IDEAL_OXYGENS  # 24

# Output row positions (Normalized Analysis box).
R_TOTAL = 24  # total wt%, directly under CaO
R_CAT = 26    # first cation row (Si)


def mw(ox):
    return OXIDES[ox][0]


def n_cat(ox):
    return OXIDES[ox][1]


def n_oxy(ox):
    return OXIDES[ox][2]


def charge(ox):
    return OXIDES[ox][3]


# --------------------------------------------------------------------------
# The calculation for ONE analysis.
# --------------------------------------------------------------------------
def recalculate(wt_in, zero_negatives=True):
    """Recalculate one garnet analysis.

    wt_in: dict {oxide: wt%} for the 9 oxides in ORDER.
    zero_negatives: if True, negative wt% values are set to 0 first.

    Returns a dict with the normalized wt%, cations and all derived values.
    Spreadsheet cell references are given in comments so each step can be
    checked against the original sheet.
    """
    wt = dict(wt_in)
    if not any(v > 0 for v in wt.values()):
        raise ValueError("analysis has no positive oxide values (all blank, zero "
                         "or negative), so it cannot be normalized")
    zeroed = []
    if zero_negatives:
        for ox in ORDER:
            if wt[ox] < 0:
                zeroed.append(ox)
                wt[ox] = 0.0

    fe2o3_measured = wt["Fe2O3"] > 0  # spreadsheet test: B15>0

    # Step 1: moles of cations (column C) and oxygens (column D).
    cat_mol = {ox: n_cat(ox) * wt[ox] / mw(ox) for ox in ORDER}
    oxy_mol = {ox: n_oxy(ox) * wt[ox] / mw(ox) for ox in ORDER}

    # Step 2: normalize (column E).
    # Measured Fe2O3 -> 12 oxygens; otherwise -> 8 cations.
    if fe2o3_measured:
        factor = IDEAL_OXYGENS / sum(oxy_mol.values())
    else:
        factor = IDEAL_CATIONS / sum(cat_mol.values())
    norm_cat = {ox: cat_mol[ox] * factor for ox in ORDER}

    # Step 3: charge balance (E24) and Fe3+ (G15), Fe2+ (G16).
    charge_norm = sum(charge(ox) * norm_cat[ox] for ox in ORDER)
    cations = dict(norm_cat)  # column G
    if not fe2o3_measured:
        fe3 = IDEAL_CHARGE - charge_norm
        cations["Fe2O3"] = fe3 if fe3 > 0 else 0.0
        cations["FeO"] = norm_cat["FeO"] - cations["Fe2O3"]

    # Oxygens after the Fe split (column H).
    oxygens = {ox: cations[ox] * n_oxy(ox) / n_cat(ox) for ox in ORDER}

    # Final charge (G24) - used for the charge note (E23).
    charge_final = sum(charge(ox) * cations[ox] for ox in ORDER)

    # Step 4: split FeO wt% into FeO + Fe2O3 (B36, B37).
    fe3, fe2 = cations["Fe2O3"], cations["FeO"]
    out_wt = dict(wt)
    if fe2o3_measured:
        # NOTE: the spreadsheet's B36 shows G15 (Fe3+ cations) here, which
        # looks like a bug. The measured Fe2O3 wt% is reported instead.
        out_wt["Fe2O3"] = wt["Fe2O3"]
        out_wt["FeO"] = wt["FeO"]
    elif fe3 + fe2 != 0:
        out_wt["Fe2O3"] = (mw("Fe2O3") / (2 * mw("FeO"))) * wt["FeO"] * fe3 / (fe3 + fe2)
        out_wt["FeO"] = wt["FeO"] * fe2 / (fe2 + fe3)
    else:
        out_wt["Fe2O3"] = 0.0
        out_wt["FeO"] = 0.0

    # Step 5: totals and X(Fe) (B43, E42, E43, H42, H43).
    def ratio(a, b):
        return a / b if b != 0 else None

    mg = cations["MgO"]
    result = {
        "wt": out_wt,
        "cations": cations,
        "total_wt": sum(out_wt.values()),
        "total_cations": sum(cations.values()),
        "total_oxygens": sum(oxygens.values()),
        "XFe_total": ratio(fe3 + fe2, fe3 + fe2 + mg),   # FeT/(FeT+Mg)
        "XFe_ferrous": ratio(fe2, fe2 + mg),               # Fe2/(Fe2+Mg)
        "charge": charge_final,
        "fe2o3_measured": fe2o3_measured,
        "zeroed": zeroed,
        "input_total": sum(wt_in.values()),
    }

    # Site totals (used only for the site notes, B59:D59).
    cubic = cations["FeO"] + cations["MnO"] + cations["MgO"] + cations["CaO"]
    octa = cations["TiO2"] + cations["Al2O3"] + cations["Cr2O3"] + cations["Fe2O3"]
    tetra = cations["SiO2"]

    # Notes, worded as in the spreadsheet (E23, E58, E59, E60).
    def note(value, low, high, low_text, high_text):
        if value < low:
            return low_text
        if value > high:
            return high_text
        return ""

    result["charge_note"] = note(charge_final, 23.95, 24.05,
                                 "insufficient cation charge", "too much cation charge")
    result["cubic_note"] = note(cubic, 2.985, 3.015,
                                "deficiency of cubic cations", "excess cubic cations")
    result["oct_note"] = note(octa, 1.985, 2.015,
                              "deficiency of octahedral cations", "excess octahedral cations")
    result["tet_note"] = note(tetra, 2.985, 3.015,
                              "deficiency of tetrahedral cations", "excess tetrahedral cations")
    result["fe_note"] = ("Fe3+ exceeds total Fe (Fe2+ is negative)"
                         if cations["FeO"] < 0 else "")
    return result


# --------------------------------------------------------------------------
# Reading the input file.
# --------------------------------------------------------------------------
def column_index(letters):
    """'A' -> 1, 'L' -> 12, 'AA' -> 27."""
    n = 0
    for ch in letters.strip().upper():
        if not "A" <= ch <= "Z":
            raise ValueError(f"'{letters}' is not a column letter")
        n = n * 26 + (ord(ch) - ord("A") + 1)
    return n


def column_letter(index):
    """12 -> 'L'."""
    s = ""
    while index:
        index, r = divmod(index - 1, 26)
        s = chr(ord("A") + r) + s
    return s


def read_grid(path, sheet_name):
    """Return (sheet name used, function cell(row, col) -> value), 1-based."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xls":
        try:
            import xlrd
        except ImportError:
            sys.exit("Reading .xls files needs the 'xlrd' package. "
                     "Install it with:  pip install xlrd")
        book = xlrd.open_workbook(path)
        names = book.sheet_names()
        name = pick_sheet(names, sheet_name)
        sh = book.sheet_by_name(name)

        def cell(r, c):
            if r - 1 >= sh.nrows or c - 1 >= sh.ncols:
                return None
            v = sh.cell_value(r - 1, c - 1)
            return None if v == "" else v
        return name, cell, sh.ncols
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        book = openpyxl.load_workbook(path, data_only=True, read_only=True)
        name = pick_sheet(book.sheetnames, sheet_name)
        rows = [list(r) for r in book[name].iter_rows(values_only=True)]
        ncols = max((len(r) for r in rows), default=0)

        def cell(r, c):
            if r - 1 >= len(rows) or c - 1 >= len(rows[r - 1]):
                return None
            v = rows[r - 1][c - 1]
            return None if v == "" else v
        return name, cell, ncols
    sys.exit(f"Unsupported file type '{ext}'. Use a .xls or .xlsx file.")


def pick_sheet(names, wanted):
    if wanted:
        if wanted not in names:
            sys.exit(f"Sheet '{wanted}' not found. Sheets in this file: {', '.join(names)}")
        return wanted
    if "Garnet" in names:
        return "Garnet"
    return names[0]


def to_number(value, where):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip())
    except ValueError:
        sys.exit(f"Cell {where} contains '{value}', which is not a number. "
                 "Fix or delete it and run again.")


def read_analyses(path, sheet_name, first_col):
    name, cell, ncols = read_grid(path, sheet_name)
    start = column_index(first_col)
    label_col = start - 1

    # Check the oxide labels in the column left of the data (column K).
    warnings = []
    if label_col >= 1:
        for i, ox in enumerate(ORDER):
            lab = cell(2 + i, label_col)
            if lab is not None and ox.lower() not in str(lab).lower().replace(" ", ""):
                warnings.append(f"Row {2 + i}: expected {ox} but the label in column "
                                f"{column_letter(label_col)} says '{lab}'. Check the row order.")

    analyses = []
    for c in range(start, ncols + 1):
        label = cell(1, c)
        raw = [cell(2 + i, c) for i in range(len(ORDER))]
        if label is None and all(v is None for v in raw):
            continue  # empty column
        letter = column_letter(c)
        values = [to_number(v, f"{letter}{2 + i}") for i, v in enumerate(raw)]
        blanks = [ORDER[i] for i, v in enumerate(values) if v is None]
        wt = {ox: (v if v is not None else 0.0) for ox, v in zip(ORDER, values)}
        analyses.append({
            "label": str(label) if label is not None else f"(column {letter})",
            "column": letter,
            "raw": raw,
            "wt": wt,
            "blanks": blanks,
            # Nothing to normalize: all oxides blank, zero or negative.
            "empty": not any(v > 0 for v in wt.values()),
        })
    return name, analyses, warnings


# --------------------------------------------------------------------------
# Writing the output workbook (layout matches the spreadsheet).
# --------------------------------------------------------------------------
def write_output(path, analyses, results, first_col, total_min, total_max,
                 zero_negatives):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Garnet"
    start = column_index(first_col)
    lab = max(start - 1, 1)  # label column (K)
    bold = Font(bold=True)
    red = PatternFill("solid", fgColor="FFC7CE")
    yellow = PatternFill("solid", fgColor="FFEB9C")

    # Rows 2-10: input oxides, as given.
    input_labels = ["SiO2 WT%", "TiO2 WT%", "Al2O3 WT%", "Cr2O3 WT%", "Fe2O3",
                    "FeO WT%", "MnO WT%", "MgO WT%", "CaO WT%"]
    for i, t in enumerate(input_labels):
        ws.cell(2 + i, lab, t)

    # Rows 13-38: the Normalized Analysis box.
    #   15-23 wt%, 24 total wt%, 26-34 cations, 35-36 totals, 37-38 X(Fe)
    ws.cell(13, lab, "Normalized Analysis").font = bold
    ws.cell(14, lab, "oxide").font = bold
    for i, ox in enumerate(ORDER):
        ws.cell(15 + i, lab, ox)
    ws.cell(R_TOTAL, lab, "total").font = bold
    ws.cell(25, lab, "cations").font = bold
    for i, ox in enumerate(ORDER):
        ws.cell(R_CAT + i, lab, OXIDES[ox][4])
    for r, t in [(35, "tot. cat."), (36, "tot. oxy."),
                 (37, "FeT/(FeT+Mg)"), (38, "Fe2/(Fe2+Mg)")]:
        ws.cell(r, lab, t)

    # Rows 40+: flags.
    ws.cell(40, lab, "flags").font = bold
    flag_rows = [
        (41, "input total wt%"),
        (42, "total check"),
        (43, "negatives set to 0" if zero_negatives else "negative values"),
        (44, "blank cells (used as 0)"),
        (45, "Fe2O3 source"),
        (46, "charge note"),
        (47, "cubic site note"),
        (48, "octahedral site note"),
        (49, "tetrahedral site note"),
        (50, "iron note"),
    ]
    for r, t in flag_rows:
        ws.cell(r, lab, t)

    for j, (a, res) in enumerate(zip(analyses, results)):
        c = start + j
        ws.cell(1, c, a["label"]).font = bold
        for i, v in enumerate(a["raw"]):
            ws.cell(2 + i, c, v)
        ws.cell(14, c, a["label"]).font = bold
        for i, ox in enumerate(ORDER):
            ws.cell(15 + i, c, res["wt"][ox])
            ws.cell(R_CAT + i, c, res["cations"][ox])
        ws.cell(R_TOTAL, c, res["total_wt"]).font = bold
        ws.cell(35, c, res["total_cations"])
        ws.cell(36, c, res["total_oxygens"])
        ws.cell(37, c, res["XFe_total"])
        ws.cell(38, c, res["XFe_ferrous"])

        t = res["input_total"]
        ws.cell(41, c, t)
        if t < total_min:
            check = f"LOW (< {total_min})"
        elif t > total_max:
            check = f"HIGH (> {total_max})"
        else:
            check = "OK"
        cc = ws.cell(42, c, check)
        if check != "OK":
            cc.fill = red
            ws.cell(1, c).fill = red
        negs = [ox for ox in ORDER if a["wt"][ox] < 0]
        ws.cell(43, c, ", ".join(negs))
        bc = ws.cell(44, c, ", ".join(a["blanks"]))
        if a["blanks"]:
            bc.fill = yellow
        ws.cell(45, c, "measured" if res["fe2o3_measured"] else "charge balance")
        ws.cell(46, c, res["charge_note"])
        ws.cell(47, c, res["cubic_note"])
        ws.cell(48, c, res["oct_note"])
        ws.cell(49, c, res["tet_note"])
        fc = ws.cell(50, c, res["fe_note"])
        if res["fe_note"]:
            fc.fill = red
            ws.cell(1, c).fill = red

        ws.column_dimensions[column_letter(c)].width = 22
        for r in range(41, 51):
            ws.cell(r, c).alignment = Alignment(wrap_text=True, vertical="top")

    ws.column_dimensions[column_letter(lab)].width = 24
    ws.freeze_panes = ws.cell(2, start)

    # A second sheet explaining the run.
    info = wb.create_sheet("About")
    lines = [
        "Produced by garnet_recalc.py",
        "Method: normalize to 8 cations (all Fe as FeO), Fe3+ = 24 - cation charge;",
        "  if measured Fe2O3 > 0: normalize to 12 oxygens, no Fe3+ recalculation.",
        f"Negative wt% values set to 0 before calculating: {'yes' if zero_negatives else 'no'}",
        f"Total check range: {total_min} - {total_max} wt% (input total, all Fe as FeO)",
        "Rows 2-10: input exactly as read.",
        "Rows 13-38: Normalized Analysis box - wt% (15-23), total wt% (24), cations (26-34),",
        "  total cations (35), total oxygens (36), X(Fe) (37-38). Rows 40-50: flags.",
        "Red label = total out of range or Fe2+ negative.",
    ]
    for i, t in enumerate(lines, 1):
        info.cell(i, 1, t)
    info.column_dimensions["A"].width = 100

    wb.save(path)


# --------------------------------------------------------------------------
# Output-file safety checks.
# --------------------------------------------------------------------------
def check_output_path(input_path, output_path, overwrite=False,
                      ask=input, interactive=None):
    """Stop (sys.exit) if writing output_path would be unsafe.

    - Never allow the output to be the input file.
    - Output must end in .xlsx.
    - If the output already exists: replace it only with overwrite=True or
      after the user answers 'y'. With no one to ask, refuse.
    """
    if os.path.splitext(output_path)[1].lower() != ".xlsx":
        sys.exit(f"The output file must end in .xlsx (got '{output_path}').")

    same = os.path.abspath(input_path) == os.path.abspath(output_path)
    if not same and os.path.exists(output_path):
        same = os.path.samefile(input_path, output_path)
    if same:
        sys.exit("The output file is the same as the input file. Refusing to "
                 "overwrite your original data. Choose another name with -o.")

    if os.path.exists(output_path) and not overwrite:
        if interactive is None:
            interactive = sys.stdin.isatty()
        if not interactive:
            sys.exit(f"Output file already exists: {output_path}\n"
                     "Use --overwrite to replace it, or choose another name with -o.")
        answer = ask(f"Output file already exists: {output_path}\n"
                     "Replace it? [y/N] ").strip().lower()
        if answer not in ("y", "yes"):
            sys.exit("Stopped. Nothing was written. Choose another name with -o.")


# --------------------------------------------------------------------------
# Command line.
# --------------------------------------------------------------------------
def main(argv=None):
    p = argparse.ArgumentParser(
        description="Recalculate garnet microprobe analyses in bulk "
                    "(Fe3+ from charge balance, 8 cations / 12 oxygens).")
    p.add_argument("input", help="input .xls or .xlsx file")
    p.add_argument("-o", "--output",
                   help="output .xlsx file (default: <input name>_garnet_results.xlsx)")
    p.add_argument("--sheet", help="sheet to read (default: 'Garnet' if present, else the first sheet)")
    p.add_argument("--first-column", default="L",
                   help="column of the first analysis (default: L)")
    p.add_argument("--total-min", type=float, default=98.5,
                   help="flag analyses with an input total below this (default: 98.5)")
    p.add_argument("--total-max", type=float, default=101.5,
                   help="flag analyses with an input total above this (default: 101.5)")
    p.add_argument("--keep-negatives", action="store_true",
                   help="do NOT set negative values to 0 (reproduces the original spreadsheet exactly)")
    p.add_argument("--overwrite", action="store_true",
                   help="replace the output file without asking if it already exists "
                        "(the input file is never overwritten)")
    args = p.parse_args(argv)

    if not os.path.exists(args.input):
        sys.exit(f"Input file not found: {args.input}")
    output = args.output or os.path.splitext(args.input)[0] + "_garnet_results.xlsx"
    check_output_path(args.input, output, overwrite=args.overwrite)
    zero_neg = not args.keep_negatives

    sheet, analyses, warnings = read_analyses(args.input, args.sheet, args.first_column)
    if not analyses:
        sys.exit(f"No analyses found in sheet '{sheet}' from column {args.first_column} onwards.")
    for w in warnings:
        print("WARNING:", w)

    # Columns with a label but no usable oxide values cannot be normalized
    # (dividing by a total of zero). Skip them and say which ones they were.
    skipped = [a for a in analyses if a["empty"]]
    analyses = [a for a in analyses if not a["empty"]]
    for a in skipped:
        print(f"WARNING: skipped column {a['column']} ('{a['label']}'): rows 2-10 "
              "are all blank, zero or negative.")
    if not analyses:
        sys.exit(f"No usable analyses in sheet '{sheet}' from column "
                 f"{args.first_column} onwards: every column has blank or zero "
                 "oxide values in rows 2-10.\n"
                 "Check that the data are in rows 2-10 starting at column "
                 f"{args.first_column} (use --first-column / --sheet if not).\n"
                 "If the cells contain formulas, open the file in Excel, save it, "
                 "and run again (or paste the values as numbers).")

    results = [recalculate(a["wt"], zero_negatives=zero_neg) for a in analyses]
    write_output(output, analyses, results, args.first_column,
                 args.total_min, args.total_max, zero_neg)

    # Console summary.
    bad = [(a["label"], r["input_total"]) for a, r in zip(analyses, results)
           if not args.total_min <= r["input_total"] <= args.total_max]
    fe_bad = [a["label"] for a, r in zip(analyses, results) if r["fe_note"]]
    print(f"Read {len(analyses)} analyses from sheet '{sheet}'.")
    print(f"Analyses with a total outside {args.total_min}-{args.total_max} wt%: {len(bad)}")
    for label, t in bad:
        print(f"   {label}: {t:.2f}")
    if fe_bad:
        print(f"Analyses where Fe3+ exceeds total Fe: {len(fe_bad)}")
        for label in fe_bad:
            print(f"   {label}")
    print(f"Results written to: {output}")


if __name__ == "__main__":
    main()
