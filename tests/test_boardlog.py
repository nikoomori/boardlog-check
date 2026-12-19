import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

from boardlog import InputError, evaluate, load_plan
from boardlog.__main__ import main
from boardlog.report import html_report, text_report

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
HEADER = "run,point,value,unit\n"


def plan():
    with (EXAMPLES / "plan.json").open(encoding="utf-8") as f:
        return load_plan(f)


def check(body):
    return evaluate(plan(), io.StringIO(HEADER + body))


class Checks(unittest.TestCase):
    def test_sample(self):
        with (EXAMPLES / "bench.csv").open(encoding="utf-8") as f:
            report = evaluate(plan(), f)
        self.assertFalse(report["ok"])
        self.assertEqual(report["counts"], {"PASS": 6, "LOW": 1, "HIGH": 1, "MISSING": 1})
        self.assertEqual(report["results"][4]["outside_v"], "-0.14")
        self.assertIsNone(report["results"][5]["value_v"])
        self.assertIsNone(report["results"][5]["outside_v"])
        self.assertEqual(report["results"][8]["outside_v"], "0.05")
        self.assertIn("A02 / TP3  MISSING", text_report(report))

    def test_unit_and_inclusive_boundaries(self):
        report = check("r,TP3,1710,mV\nr,TP2,3.45,V\nr,TP1,4.75,V")
        self.assertTrue(report["ok"])
        self.assertEqual([row["value_v"] for row in report["results"]], ["4.75", "3.45", "1.71"])

    def test_decimal_precision(self):
        row = check("r,TP2,3149.999999999,mV")["results"][1]
        self.assertEqual(row["status"], "LOW")
        self.assertEqual(row["outside_v"], "-0.000000000001")

    def test_negative_rail(self):
        obj = {"name": "b", "points": [{"id": "p", "net": "n", "min_v": "-2", "max_v": "-1"}]}
        result = evaluate(load_plan(io.StringIO(json.dumps(obj))), io.StringIO(HEADER + "r,p,-1500,mV"))
        self.assertTrue(result["ok"])

    def test_interleaved_runs(self):
        res = check('B,TP2,3.2,V\n"A,4",TP2,3.3,V\nB,TP1,5,V\n')
        self.assertEqual([r["run"] for r in res["results"]], ["B"]*3 + ["A,4"]*3)
        self.assertEqual(res["counts"]["MISSING"], 3)

    def test_invalid_rows(self):
        rows = ["", "a,TP1,3,V,extra", ",TP1,3,V", "a,TP1,1", "a,T,1,V",
                "a,TP1,5000,mv", "a,TP1,3,V\n a , TP1 ,4,V", '"a,TP1,3,V']
        for row in rows:
            with self.subTest(row=row), self.assertRaises(InputError):
                check(row)

    def test_invalid_values(self):
        for value in ["", "nan", "inf", "1e-5", "1" * 40, "1.0000000001", "5 V", "４"]:
            with self.subTest(value=value), self.assertRaises(InputError):
                check(f"run,TP1,{value},V")

    def test_bad_header(self):
        with self.assertRaises(InputError):
            evaluate(plan(), io.StringIO("run,point,value,value\nA,TP1,3,V"))

    def test_bad_plans(self):
        p = {"id": "p", "net": "n", "min_v": "1", "max_v": "2"}
        for points in [[], [p, p], [dict(p, min_v=1)], [dict(p, max_v="1")],
                       [dict(p, net="")], [dict(p, x="v")], [None]]:
            raw = json.dumps({"name": "demo", "points": points})
            with self.subTest(raw=raw), self.assertRaises(InputError):
                load_plan(io.StringIO(raw))
        for raw in ["[]", "{", '{"name":"a","name":"b","points":[]}']:
            with self.assertRaises(InputError):
                load_plan(io.StringIO(raw))

    def test_html_escapes_labels(self):
        report = check("<script>&,TP2,3030,mV")
        page = html_report(report)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;&amp;", page)
        self.assertIn("3.03 V", page)
        self.assertEqual(page.count("<article>"), 3)


class CommandLine(unittest.TestCase):
    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(EXAMPLES / "plan.json"), *map(str, args)])
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.call(EXAMPLES / "pass.csv")[0], 0)
        code, data, err = self.call(EXAMPLES / "bench.csv", "--json")
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(json.loads(data)["counts"]["PASS"], 6)
        self.assertEqual(self.call(EXAMPLES / "absent.csv")[0], 2)

    def test_bom_and_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            page = Path(tmp) / "report.html"
            path.write_text(HEADER + "板1,TP2,3.3,V", encoding="utf-8-sig")
            self.assertEqual(self.call(path, "--html", page)[0], 1)
            before = page.read_bytes()
            self.assertIn("板1", before.decode("utf-8"))
            self.assertEqual(self.call(EXAMPLES / "pass.csv", "--html", page)[0], 2)
            self.assertEqual(page.read_bytes(), before)
            self.assertEqual(self.call(path, "--html", path)[0], 2)


if __name__ == "__main__":
    unittest.main()
