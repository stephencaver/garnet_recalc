/*
 * Garnet recalculation: the same calculation as garnet_recalc.py, for the
 * web page (index.html). Keep the two in step: test_garnet_recalc.py runs
 * this file through Node and checks it gives the same numbers as the Python.
 *
 * Works in the browser (as window.GarnetCalc) and in Node (require()).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.GarnetCalc = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // Constants copied from the spreadsheet's "Periodic Table" sheet
  // (identical to garnet_recalc.py).
  var O = 15.9994;
  // oxide: [molecular weight, cations per oxide, oxygens per oxide, charge, label]
  var OXIDES = {
    SiO2:  [28.0855 + 2 * O,      1, 2, 4, "Si"],
    TiO2:  [47.9 + 2 * O,         1, 2, 4, "Ti"],
    Al2O3: [2 * 26.98154 + 3 * O, 2, 3, 3, "Al"],
    Cr2O3: [2 * 51.996 + 3 * O,   2, 3, 3, "Cr"],
    Fe2O3: [2 * 55.847 + 3 * O,   2, 3, 3, "Fe3"],
    FeO:   [55.847 + O,           1, 1, 2, "Fe2"],
    MnO:   [54.938 + O,           1, 1, 2, "Mn"],
    MgO:   [24.305 + O,           1, 1, 2, "Mg"],
    CaO:   [40.08 + O,            1, 1, 2, "Ca"]
  };
  var ORDER = ["SiO2", "TiO2", "Al2O3", "Cr2O3", "Fe2O3", "FeO", "MnO", "MgO", "CaO"];
  var IDEAL_CATIONS = 8.0, IDEAL_OXYGENS = 12.0, IDEAL_CHARGE = 24.0;

  function mw(ox) { return OXIDES[ox][0]; }
  function nCat(ox) { return OXIDES[ox][1]; }
  function nOxy(ox) { return OXIDES[ox][2]; }
  function charge(ox) { return OXIDES[ox][3]; }
  function sum(obj) { var s = 0; for (var i = 0; i < ORDER.length; i++) s += obj[ORDER[i]]; return s; }
  function map(fn) { var o = {}; ORDER.forEach(function (ox) { o[ox] = fn(ox); }); return o; }

  // ------------------------------------------------------------------
  // One analysis. See garnet_recalc.recalculate for the spreadsheet cells.
  // ------------------------------------------------------------------
  function recalculate(wtIn, zeroNegatives) {
    if (zeroNegatives === undefined) zeroNegatives = true;
    var wt = map(function (ox) { return wtIn[ox]; });
    if (!ORDER.some(function (ox) { return wt[ox] > 0; })) {
      throw new Error("analysis has no positive oxide values (all blank, zero " +
                      "or negative), so it cannot be normalized");
    }
    var zeroed = [];
    if (zeroNegatives) {
      ORDER.forEach(function (ox) { if (wt[ox] < 0) { zeroed.push(ox); wt[ox] = 0; } });
    }
    var fe2o3Measured = wt.Fe2O3 > 0;

    var catMol = map(function (ox) { return nCat(ox) * wt[ox] / mw(ox); });
    var oxyMol = map(function (ox) { return nOxy(ox) * wt[ox] / mw(ox); });
    var factor = fe2o3Measured ? IDEAL_OXYGENS / sum(oxyMol) : IDEAL_CATIONS / sum(catMol);
    var normCat = map(function (ox) { return catMol[ox] * factor; });

    var chargeNorm = 0;
    ORDER.forEach(function (ox) { chargeNorm += charge(ox) * normCat[ox]; });
    var cations = map(function (ox) { return normCat[ox]; });
    if (!fe2o3Measured) {
      var f3 = IDEAL_CHARGE - chargeNorm;
      cations.Fe2O3 = f3 > 0 ? f3 : 0;
      cations.FeO = normCat.FeO - cations.Fe2O3;
    }
    var oxygens = map(function (ox) { return cations[ox] * nOxy(ox) / nCat(ox); });
    var chargeFinal = 0;
    ORDER.forEach(function (ox) { chargeFinal += charge(ox) * cations[ox]; });

    var fe3 = cations.Fe2O3, fe2 = cations.FeO;
    var outWt = map(function (ox) { return wt[ox]; });
    if (fe2o3Measured) {
      // measured Fe2O3 wt% reported as given (see note in garnet_recalc.py)
    } else if (fe3 + fe2 !== 0) {
      outWt.Fe2O3 = (mw("Fe2O3") / (2 * mw("FeO"))) * wt.FeO * fe3 / (fe3 + fe2);
      outWt.FeO = wt.FeO * fe2 / (fe2 + fe3);
    } else {
      outWt.Fe2O3 = 0; outWt.FeO = 0;
    }

    function ratio(a, b) { return b !== 0 ? a / b : null; }
    var mg = cations.MgO;
    var result = {
      wt: outWt,
      cations: cations,
      total_wt: sum(outWt),
      total_cations: sum(cations),
      total_oxygens: sum(oxygens),
      XFe_total: ratio(fe3 + fe2, fe3 + fe2 + mg),
      XFe_ferrous: ratio(fe2, fe2 + mg),
      charge: chargeFinal,
      fe2o3_measured: fe2o3Measured,
      zeroed: zeroed,
      input_total: sum(wtIn)
    };

    var cubic = cations.FeO + cations.MnO + cations.MgO + cations.CaO;
    var octa = cations.TiO2 + cations.Al2O3 + cations.Cr2O3 + cations.Fe2O3;
    var tetra = cations.SiO2;
    function note(v, lo, hi, loText, hiText) { return v < lo ? loText : (v > hi ? hiText : ""); }
    result.charge_note = note(chargeFinal, 23.95, 24.05, "insufficient cation charge", "too much cation charge");
    result.cubic_note = note(cubic, 2.985, 3.015, "deficiency of cubic cations", "excess cubic cations");
    result.oct_note = note(octa, 1.985, 2.015, "deficiency of octahedral cations", "excess octahedral cations");
    result.tet_note = note(tetra, 2.985, 3.015, "deficiency of tetrahedral cations", "excess tetrahedral cations");
    result.fe_note = cations.FeO < 0 ? "Fe3+ exceeds total Fe (Fe2+ is negative)" : "";
    return result;
  }

  // ------------------------------------------------------------------
  // Column letters.
  // ------------------------------------------------------------------
  function columnIndex(letters) {
    var s = String(letters).trim().toUpperCase(), n = 0;
    if (!/^[A-Z]+$/.test(s)) throw new Error("'" + letters + "' is not a column letter");
    for (var i = 0; i < s.length; i++) n = n * 26 + (s.charCodeAt(i) - 64);
    return n;
  }
  function columnLetter(index) {
    var s = "";
    while (index) { var r = (index - 1) % 26; s = String.fromCharCode(65 + r) + s; index = (index - 1 - r) / 26; }
    return s;
  }

  // ------------------------------------------------------------------
  // Reading a sheet. cell(row, col) is 1-based and returns null for blanks.
  // Returns {analyses, warnings, skipped}; throws Error for bad cells.
  // ------------------------------------------------------------------
  function toNumber(v, where) {
    if (v === null || v === undefined) return null;
    if (typeof v === "number") return v;
    var s = String(v).trim();
    var n = Number(s);
    if (s === "" || isNaN(n)) {
      throw new Error("Cell " + where + " contains '" + v + "', which is not a number. " +
                      "Fix or delete it and try again.");
    }
    return n;
  }

  function readAnalyses(cell, ncols, firstCol) {
    var start = columnIndex(firstCol || "L");
    var labelCol = start - 1;
    var warnings = [];
    if (labelCol >= 1) {
      ORDER.forEach(function (ox, i) {
        var lab = cell(2 + i, labelCol);
        if (lab !== null && String(lab).toLowerCase().replace(/ /g, "").indexOf(ox.toLowerCase()) < 0) {
          warnings.push("Row " + (2 + i) + ": expected " + ox + " but the label in column " +
                        columnLetter(labelCol) + " says '" + lab + "'. Check the row order.");
        }
      });
    }
    var analyses = [], skipped = [];
    for (var c = start; c <= ncols; c++) {
      var label = cell(1, c);
      var raw = ORDER.map(function (_, i) { return cell(2 + i, c); });
      if (label === null && raw.every(function (v) { return v === null; })) continue;
      var letter = columnLetter(c);
      var values = raw.map(function (v, i) { return toNumber(v, letter + (2 + i)); });
      var wt = {}, blanks = [];
      ORDER.forEach(function (ox, i) {
        wt[ox] = values[i] === null ? 0 : values[i];
        if (values[i] === null) blanks.push(ox);
      });
      var a = {
        label: label !== null ? String(label) : "(column " + letter + ")",
        column: letter, raw: raw, wt: wt, blanks: blanks,
        empty: !ORDER.some(function (ox) { return wt[ox] > 0; })
      };
      (a.empty ? skipped : analyses).push(a);
    }
    return { analyses: analyses, warnings: warnings, skipped: skipped };
  }

  // ------------------------------------------------------------------
  // Output grid in the same layout as garnet_recalc.py's workbook.
  // Returns an array of rows (array of arrays, row 1 first).
  // ------------------------------------------------------------------
  function outputGrid(analyses, results, opts) {
    var start = columnIndex(opts.firstCol || "L");
    var lab = Math.max(start - 1, 1);
    var rows = [];
    function put(r, c, v) {
      while (rows.length < r) rows.push([]);
      var row = rows[r - 1];
      while (row.length < c) row.push(null);
      row[c - 1] = v;
    }
    ["SiO2 WT%", "TiO2 WT%", "Al2O3 WT%", "Cr2O3 WT%", "Fe2O3", "FeO WT%", "MnO WT%",
     "MgO WT%", "CaO WT%"].forEach(function (t, i) { put(2 + i, lab, t); });
    put(13, lab, "Normalized Analysis");
    put(14, lab, "oxide");
    ORDER.forEach(function (ox, i) { put(15 + i, lab, ox); put(26 + i, lab, OXIDES[ox][4]); });
    put(24, lab, "total");
    put(25, lab, "cations");
    put(35, lab, "tot. cat."); put(36, lab, "tot. oxy.");
    put(37, lab, "FeT/(FeT+Mg)"); put(38, lab, "Fe2/(Fe2+Mg)");
    put(40, lab, "flags");
    [[41, "input total wt%"], [42, "total check"],
     [43, opts.zeroNegatives ? "negatives set to 0" : "negative values"],
     [44, "blank cells (used as 0)"], [45, "Fe2O3 source"], [46, "charge note"],
     [47, "cubic site note"], [48, "octahedral site note"], [49, "tetrahedral site note"],
     [50, "iron note"]].forEach(function (p) { put(p[0], lab, p[1]); });

    analyses.forEach(function (a, j) {
      var res = results[j], c = start + j;
      put(1, c, a.label);
      a.raw.forEach(function (v, i) { put(2 + i, c, v); });
      put(14, c, a.label);
      ORDER.forEach(function (ox, i) { put(15 + i, c, res.wt[ox]); put(26 + i, c, res.cations[ox]); });
      put(24, c, res.total_wt);
      put(35, c, res.total_cations); put(36, c, res.total_oxygens);
      put(37, c, res.XFe_total); put(38, c, res.XFe_ferrous);
      put(41, c, res.input_total);
      put(42, c, totalCheck(res.input_total, opts.totalMin, opts.totalMax));
      put(43, c, ORDER.filter(function (ox) { return a.wt[ox] < 0; }).join(", "));
      put(44, c, a.blanks.join(", "));
      put(45, c, res.fe2o3_measured ? "measured" : "charge balance");
      put(46, c, res.charge_note); put(47, c, res.cubic_note);
      put(48, c, res.oct_note); put(49, c, res.tet_note); put(50, c, res.fe_note);
    });
    return rows;
  }

  function totalCheck(t, lo, hi) {
    if (t < lo) return "LOW (< " + lo + ")";
    if (t > hi) return "HIGH (> " + hi + ")";
    return "OK";
  }

  var ABOUT = [
    "Produced by the garnet recalculation web page (same method as garnet_recalc.py)",
    "Method: normalize to 8 cations (all Fe as FeO), Fe3+ = 24 - cation charge;",
    "  if measured Fe2O3 > 0: normalize to 12 oxygens, no Fe3+ recalculation.",
    "Rows 2-10: input exactly as read.",
    "Rows 13-38: Normalized Analysis box - wt% (15-23), total wt% (24), cations (26-34),",
    "  total cations (35), total oxygens (36), X(Fe) (37-38). Rows 40-50: flags."
  ];

  return {
    OXIDES: OXIDES, ORDER: ORDER,
    recalculate: recalculate, readAnalyses: readAnalyses, outputGrid: outputGrid,
    totalCheck: totalCheck, columnIndex: columnIndex, columnLetter: columnLetter,
    ABOUT: ABOUT
  };
});
