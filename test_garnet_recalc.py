"""
Checks that garnet_recalc.py gives the same numbers as the original
spreadsheet (FeO_separation_sheet.xls, Garnet sheet).

Run with:   python test_garnet_recalc.py
All tests should print "ok". Run this after any change to garnet_recalc.py.
"""
import json
import os
import random
import shutil
import subprocess
import tempfile
import unittest

import garnet_recalc as g

# Analysis grt2 as entered in the spreadsheet's calculator
# (cells B11:B19). Note Cr2O3 is negative.
GRT2 = {"SiO2": 36.6921, "TiO2": 0.003564, "Al2O3": 21.2581, "Cr2O3": -0.01136,
        "Fe2O3": 0, "FeO": 37.5541, "MnO": 0.638546, "MgO": 3.58973, "CaO": 0.815125}

# Values the spreadsheet calculated for grt2 (cells B36, B37, B43, E32:E43, H42, H43).
GRT2_SHEET = {
    "Fe2O3_wt": 1.96264977105559, "FeO_wt": 35.7880861244172, "total_wt": 100.736540895473,
    "cations": {"SiO2": 2.93796357609695, "TiO2": 0.000214601267810395,
                "Al2O3": 2.00610660190964, "Cr2O3": -0.000719163413682004,
                "Fe2O3": 0.118256206774515, "FeO": 2.39644963797166,
                "MnO": 0.0433063684692537, "MgO": 0.428493431499477,
                "CaO": 0.0699287394243779},
    "total_cations": 8, "total_oxygens": 12,
    "XFe_total": 0.854412361759594, "XFe_ferrous": 0.848317852444475,
}

# Analysis grt1, raw input (L2:L10) and pasted results (L19:L33).
GRT1 = {"SiO2": 36.7206, "TiO2": 0.004054, "Al2O3": 21.1906, "Cr2O3": 0,
        "Fe2O3": 0, "FeO": 37.3529, "MnO": 0.6186, "MgO": 3.6967, "CaO": 0.748026}
GRT1_SHEET = {
    "Fe2O3_wt": 1.79461287251889, "FeO_wt": 35.7380875760477,
    "cations": {"SiO2": 2.94435019679303, "TiO2": 0.000244446705142674,
                "Al2O3": 2.00252833858428, "Cr2O3": 0, "Fe2O3": 0.108282374419368,
                "FeO": 2.39644241185003, "MnO": 0.042012192737203,
                "MgO": 0.44187806889241, "CaO": 0.0642619700185371},
}

TOL = 1e-9


class MatchesSpreadsheet(unittest.TestCase):
    def check(self, res, sheet):
        self.assertAlmostEqual(res["wt"]["Fe2O3"], sheet["Fe2O3_wt"], delta=TOL)
        self.assertAlmostEqual(res["wt"]["FeO"], sheet["FeO_wt"], delta=TOL)
        for ox, v in sheet["cations"].items():
            self.assertAlmostEqual(res["cations"][ox], v, delta=TOL, msg=ox)
        for key in ("total_wt", "total_cations", "total_oxygens", "XFe_total", "XFe_ferrous"):
            if key in sheet:
                self.assertAlmostEqual(res[key], sheet[key], delta=TOL, msg=key)

    def test_grt1(self):
        # grt1 has no negative values, so zeroing negatives changes nothing.
        self.check(g.recalculate(GRT1), GRT1_SHEET)

    def test_grt2_exact_spreadsheet_mode(self):
        # With negatives kept, the result must equal the spreadsheet exactly.
        self.check(g.recalculate(GRT2, zero_negatives=False), GRT2_SHEET)

    def test_grt2_negatives_zeroed(self):
        res = g.recalculate(GRT2)  # default: negatives set to 0
        self.assertEqual(res["zeroed"], ["Cr2O3"])
        self.assertEqual(res["cations"]["Cr2O3"], 0)
        self.assertAlmostEqual(res["total_cations"], 8, delta=TOL)
        self.assertAlmostEqual(res["total_oxygens"], 12, delta=TOL)
        self.assertAlmostEqual(res["charge"], 24, delta=TOL)
        # Effect of the change is small.
        self.assertAlmostEqual(res["wt"]["Fe2O3"], GRT2_SHEET["Fe2O3_wt"], delta=0.05)

    def test_measured_fe2o3(self):
        wt = dict(GRT1, Fe2O3=1.5)
        res = g.recalculate(wt)
        self.assertTrue(res["fe2o3_measured"])
        self.assertAlmostEqual(res["total_oxygens"], 12, delta=TOL)
        self.assertEqual(res["wt"]["Fe2O3"], 1.5)

    def test_total_is_sum_of_normalized_wt(self):
        res = g.recalculate(GRT1)
        self.assertAlmostEqual(res["total_wt"], sum(res["wt"].values()), delta=TOL)


class EndToEnd(unittest.TestCase):
    def test_file_round_trip(self):
        import openpyxl
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.xlsx")
            out = os.path.join(d, "out.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Garnet"
            for i, ox in enumerate(g.ORDER):
                ws.cell(2 + i, 11, ox + " WT%")
                ws.cell(2 + i, 12, GRT1[ox])
                ws.cell(2 + i, 13, GRT2[ox])
            ws.cell(1, 12, "grt1")
            ws.cell(1, 13, "grt2")
            wb.save(src)

            g.main([src, "-o", out, "--keep-negatives"])

            r = openpyxl.load_workbook(out)["Garnet"]
            self.assertEqual(r["L14"].value, "grt1")
            self.assertAlmostEqual(r["L19"].value, GRT1_SHEET["Fe2O3_wt"], delta=TOL)
            self.assertAlmostEqual(r["M24"].value, GRT2_SHEET["total_wt"], delta=TOL)
            self.assertEqual(r["K24"].value, "total")
            self.assertAlmostEqual(r["M30"].value, GRT2_SHEET["cations"]["Fe2O3"], delta=TOL)
            self.assertAlmostEqual(r["M37"].value, GRT2_SHEET["XFe_total"], delta=TOL)

    def test_empty_columns_are_skipped(self):
        import openpyxl
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.xlsx")
            out = os.path.join(d, "out.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Garnet"
            ws.cell(1, 12, "label only")          # L: label, no data
            ws.cell(1, 13, "zeros")                # M: all zeros
            for i, ox in enumerate(g.ORDER):
                ws.cell(2 + i, 13, 0)
                ws.cell(2 + i, 14, GRT1[ox])       # N: real analysis
            ws.cell(1, 14, "grt1")
            wb.save(src)

            g.main([src, "-o", out])

            r = openpyxl.load_workbook(out)["Garnet"]
            self.assertEqual(r["L14"].value, "grt1")
            self.assertIsNone(r["M14"].value)

    def test_only_empty_columns_stops_cleanly(self):
        import openpyxl
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.cell(1, 12, "label only")
            wb.save(src)
            with self.assertRaises(SystemExit):
                g.main([src, "-o", os.path.join(d, "out.xlsx")])

    def test_recalculate_all_zero_raises_clear_error(self):
        with self.assertRaises(ValueError):
            g.recalculate({ox: 0.0 for ox in g.ORDER})


HERE = os.path.dirname(os.path.abspath(__file__))
JS = os.path.join(HERE, "docs", "garnet_calc.js")


@unittest.skipUnless(shutil.which("node"), "Node.js not installed (only needed to check the web page)")
class WebPageMatchesPython(unittest.TestCase):
    """docs/garnet_calc.js (the web page) must give the same numbers as Python."""

    def run_js(self, cases):
        script = ("const g=require(process.argv[1]);let d='';"
                  "process.stdin.on('data',c=>d+=c).on('end',()=>{"
                  "const out=JSON.parse(d).map(([wt,z])=>g.recalculate(wt,z));"
                  "process.stdout.write(JSON.stringify(out));});")
        p = subprocess.run(["node", "-e", script, JS], input=json.dumps(cases),
                           capture_output=True, text=True, check=True)
        return json.loads(p.stdout)

    def test_same_results(self):
        rnd = random.Random(1)
        cases = [[GRT1, True], [GRT2, True], [GRT2, False],
                 [dict(GRT1, Fe2O3=2.5), True]]
        for _ in range(200):
            wt = {ox: max(GRT1[ox] * rnd.uniform(0.5, 1.5) + rnd.uniform(-0.05, 0.05), -0.05)
                  for ox in g.ORDER}
            wt["Fe2O3"] = rnd.choice([0, 0, 0, rnd.uniform(0, 4)])
            cases.append([wt, rnd.choice([True, False])])
        for (wt, z), js in zip(cases, self.run_js(cases)):
            py = g.recalculate(wt, zero_negatives=z)
            for key in ("total_wt", "total_cations", "total_oxygens", "XFe_total",
                        "XFe_ferrous", "charge", "input_total"):
                self.assertAlmostEqual(js[key], py[key], delta=1e-12, msg=key)
            for ox in g.ORDER:
                self.assertAlmostEqual(js["wt"][ox], py["wt"][ox], delta=1e-12)
                self.assertAlmostEqual(js["cations"][ox], py["cations"][ox], delta=1e-12)
            for key in ("fe2o3_measured", "zeroed", "charge_note", "cubic_note",
                        "oct_note", "tet_note", "fe_note"):
                self.assertEqual(js[key], py[key], msg=key)


class OutputSafety(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        self.inp = os.path.join(self.d, "data.xlsx")
        self.out = os.path.join(self.d, "data_garnet_results.xlsx")
        open(self.inp, "w").close()

    def tearDown(self):
        self.tmp.cleanup()

    def test_refuses_to_overwrite_input(self):
        with self.assertRaises(SystemExit):
            g.check_output_path(self.inp, self.inp, overwrite=True)

    def test_refuses_input_via_different_spelling(self):
        other = os.path.join(self.d, ".", "data.xlsx")
        with self.assertRaises(SystemExit):
            g.check_output_path(self.inp, other, overwrite=True)

    def test_requires_xlsx(self):
        with self.assertRaises(SystemExit):
            g.check_output_path(self.inp, os.path.join(self.d, "r.xls"))

    def test_new_file_is_fine(self):
        g.check_output_path(self.inp, self.out)  # no exception

    def test_existing_file_answer_no(self):
        open(self.out, "w").close()
        with self.assertRaises(SystemExit):
            g.check_output_path(self.inp, self.out, ask=lambda _: "n", interactive=True)

    def test_existing_file_answer_yes(self):
        open(self.out, "w").close()
        g.check_output_path(self.inp, self.out, ask=lambda _: "y", interactive=True)

    def test_existing_file_no_terminal_refuses(self):
        open(self.out, "w").close()
        with self.assertRaises(SystemExit):
            g.check_output_path(self.inp, self.out, interactive=False)

    def test_existing_file_overwrite_flag(self):
        open(self.out, "w").close()
        g.check_output_path(self.inp, self.out, overwrite=True)  # no question asked


if __name__ == "__main__":
    unittest.main(verbosity=2)
