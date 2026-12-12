import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import evaluacion as ev


ROOT = Path(__file__).resolve().parents[2]
START = 1_999_987_200_000 // ev.DAY * ev.DAY


def row(i, j, value=0.5, category="completado", strategy="short-test"):
    return {"id": f"PAPER{i}-{j}", "symbol": f"SYNTH{j}", "opened_ms": START + i * ev.DAY + j,
            "category": category, "strategy_version": strategy, "cost_pct": 0.14,
            "rr_target": 2, "track_hours": 24, "terminal_cause": "gap" if category == "no_verificable" else None,
            "policies": {p: {"net_r": value, "result": "TP1" if value >= 0 else "STOP",
                             "closed_ms": START + i * ev.DAY + j + 60_000}
                         for p in ev.POLICIES}}


def pair(path, rows, generated=START + 14 * ev.DAY, mode="live"):
    path.mkdir(parents=True, exist_ok=True)
    (path / "episodes.json").write_text(json.dumps(
        {"schema": 1, "data_mode": mode, "generated_ms": generated,
         "total": len(rows), "episodes": rows}), encoding="utf-8")
    (path / "results.json").write_text(json.dumps(
        {"schema": 1, "data_mode": mode, "generated_ms": generated,
         "cohort": {"since_ms": None, "until_ms": None},
         "coverage": {"episodes": len(rows), "reconciled": True, **{
             cat: sum(r["category"] == cat for r in rows) for cat in ev.CATEGORIES}}}), encoding="utf-8")


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.input = self.root / "input"
        self.input.mkdir()
        self.out = self.root / "out"
        self.out.mkdir()

    def render(self):
        return ev.build(self.input, START)

    def test_demo_never_entered(self):
        demo = ROOT / "docs" / "evidencia" / "RDR-006"
        report = ev.build(demo)
        self.assertIn("simulated: 1", report)
        self.assertIn("Total: 0", report)
        self.assertIn("Conclusión: muestra insuficiente.", report)

    def test_live_fixture_exclusion_and_same_bytes(self):
        group = [row(i, j, 0.75 if i < 8 else -0.25) for i in range(14) for j in range(8)]
        pair(self.input / "2026-A", group[:48], START + 7 * ev.DAY)
        pair(self.input / "2026-B", group)
        pair(self.input / "demo", [row(0, 0, 1000)], mode="fixture")
        with patch("socket.socket", side_effect=AssertionError("No se debe abrir red")):
            args = [str(self.input), str(self.out), "--inicio-ms", str(START)]
            self.assertEqual(ev.main(args), 0)
            first = (self.out / "informe.md").read_bytes()
            (self.out / "informe.md").unlink()
            self.assertEqual(ev.main(args), 0)
            self.assertEqual(first, (self.out / "informe.md").read_bytes())
        report = first.decode()
        self.assertIn("fixture: 1", report)
        self.assertIn("Total: 112", report)
        self.assertIn("Conclusión: merece seguir observándose.", report)
        self.assertIn("| TP1 | 112 | 64 | 48 | 0 | 0.3214 | 4 |", report)
        self.assertNotRegex(report, r"(?i)rentable|ganadora")
        self.assertLess(report.index("### 1. Cobertura"), report.index("### 5. Incertidumbre"))
        self.assertEqual(list(self.out.iterdir()), [self.out / "informe.md"])

    def test_block_resampling_not_individual(self):
        self.assertEqual(ev.interval([[-1.0] * 10, [2.0] * 10]), (-1.0, 2.0))

    def test_exact_minimums_and_missing_metrics(self):
        group = [row(i, j, -0.4) for i in range(10) for j in range(3)]
        pair(self.input, group)
        report = self.render()
        self.assertIn("Conclusión: la observación va en contra de", report)
        self.assertIn("| TP1 | 30 | 0 | 30 | 0 | -0.4 | 0 |", report)
        pair(self.input, group[:-1])
        self.assertIn("Conclusión: muestra insuficiente.", self.render())
        pair(self.input, [row(i, j) for i in range(9) for j in range(6)])
        self.assertIn("Conclusión: muestra insuficiente.", self.render())
        group[-1]["policies"]["tp1"]["net_r"] = None
        pair(self.input, group)
        report = self.render()
        self.assertIn("TP1: 1", report)
        self.assertIn("Conclusión: N/D.", report)

    def test_sensitivity_and_inconclusive_threshold(self):
        rows = [row(i, j, 0.08) for i in range(10) for j in range(10)]
        rows += [row(i, 40, category="no_verificable") for i in range(10)]
        rows += [row(i, 41, category="vencido_pendiente") for i in range(10)]
        rows += [row(i, 42, 100, category="excluido_solape") for i in range(10)]
        pair(self.input, rows)
        report = self.render()
        self.assertIn("| TP1 | -0.1 | [-0.1, -0.1] |", report)
        self.assertIn("Por causa: gap: 10", report)
        self.assertIn("Conclusión: N/D.", report)
        pair(self.input, [row(i, j, 0.1) for i in range(10) for j in range(9)])
        self.assertIn("Conclusión: N/D.", self.render())

    def test_interval_contains_zero(self):
        pair(self.input, [row(i, j, (-1) ** i) for i in range(10) for j in range(3)])
        self.assertIn("Conclusión: no hay evidencia a favor ni en contra.", self.render())

    def test_configurations_and_incomplete_window(self):
        rows = [row(i, j) for i in range(10) for j in range(3)]
        rows += [row(i, j + 3, -0.5, strategy="another-test") for i in range(10) for j in range(3)]
        pair(self.input, rows, START + 13 * ev.DAY)
        report = self.render()
        self.assertEqual(report.count("Total: 30."), 2)
        self.assertEqual(report.count("Conclusión: N/D."), 2)
        self.assertNotIn("Total: 60.", report)

    def test_reread_latest_state_and_exclude_after_window(self):
        old = row(0, 0, category="en_curso")
        new = row(0, 0, category="completado")
        pair(self.input / "one", [old], START + ev.DAY)
        pair(self.input / "two", [new, row(14, 0)], START + 15 * ev.DAY)
        report = self.render()
        self.assertIn("Total: 1", report)
        self.assertIn("completado: 1", report)
        self.assertIn("en_curso: 0", report)

    def test_incomplete_export_not_trusted(self):
        rows = [row(i, j, -0.4) for i in range(10) for j in range(3)]
        pair(self.input, rows)
        path = self.input / "episodes.json"
        doc = json.loads(path.read_text())
        doc["total"] = len(rows) + 1
        path.write_text(json.dumps(doc), encoding="utf-8")
        report = self.render()
        self.assertIn("Reconciled: no.", report)
        self.assertIn("Conclusión: N/D.", report)

    def test_paradas_repartidas_por_dia_no_duplicadas(self):
        pair(self.input, [])
        (self.input / "paradas.json").write_text(json.dumps(
            {"intervals": [{"start_ms": START + ev.DAY - 1000, "end_ms": START + ev.DAY + 2000},
                           {"start_ms": START + ev.DAY, "end_ms": START + ev.DAY + 3000}]}))
        result = self.render()
        self.assertIn(f"{ev.utc(START)[:10]}: 1 s; {ev.utc(START + ev.DAY)[:10]}: 3 s", result)

    def test_refuses_to_follow_output_symlink(self):
        pair(self.input, [])
        elsewhere = self.root / "elsewhere"
        elsewhere.write_text("keep")
        (self.out / "informe.md").symlink_to(elsewhere)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            ev.main([str(self.input), str(self.out)])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(elsewhere.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
