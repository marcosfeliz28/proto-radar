import contextlib
from collections import Counter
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
            "policies": {p: {"net_r": value, "result": p.upper() if value >= 0 else "STOP",
                             "closed_ms": START + i * ev.DAY + j + 60_000}
                         for p in ev.POLICIES}}


def pair(path, rows, generated=START + 14 * ev.DAY, mode="live"):
    path.mkdir(parents=True, exist_ok=True)
    (path / "episodes.json").write_text(json.dumps(
        {"schema": 1, "data_mode": mode, "generated_ms": generated,
         "total": len(rows), "episodes": rows}), encoding="utf-8")
    groups = Counter(ev.config(r) for r in rows)
    (path / "results.json").write_text(json.dumps(
        {"schema": 1, "data_mode": mode, "generated_ms": generated,
         "cohort": {"basis": "episodes_by_opened", "since_ms": None, "until_ms": None,
                    "mixed_config": len(groups) > 1,
                    "config_groups": [dict(zip(ev.CONFIG, key), episodes=count)
                                      for key, count in groups.items()]},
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

    def test_contradictory_declared_configurations_block_conclusion(self):
        rows = [row(i, j) for i in range(14) for j in range(8)]
        pair(self.input, rows)
        path = self.input / "results.json"
        doc = json.loads(path.read_text())
        group = doc["cohort"]["config_groups"][0]
        doc["cohort"].update(mixed_config=True, config_groups=[
            dict(group, episodes=56), dict(group, strategy_version="otra-configuracion", episodes=56)])
        path.write_text(json.dumps(doc))
        report = self.render()
        self.assertFalse(ev.collect(self.input)[3])
        self.assertIn("Reconciled: no.", report)
        self.assertIn("Conclusión: N/D.", report)
        self.assertNotIn("Conclusión: merece seguir observándose.", report)

    def test_false_mixed_flag_does_not_hide_two_actual_groups(self):
        rows = [row(i, j, strategy="A" if j < 4 else "B") for i in range(14) for j in range(8)]
        pair(self.input, rows)
        path = self.input / "results.json"
        doc = json.loads(path.read_text())
        doc["cohort"]["mixed_config"] = False
        path.write_text(json.dumps(doc))
        report = self.render()
        self.assertFalse(ev.collect(self.input)[3])
        self.assertEqual(report.count("Reconciled: no."), 2)

    def test_filtered_results_with_false_coverage_are_not_trusted(self):
        rows = [row(i, j) for i in range(14) for j in range(8)]
        pair(self.input, rows)
        path = self.input / "results.json"
        doc = json.loads(path.read_text())
        doc["cohort"]["since_ms"] = START
        doc["coverage"].update(episodes=999, completado=999)
        path.write_text(json.dumps(doc))
        report = self.render()
        self.assertFalse(ev.collect(self.input)[3])
        self.assertIn("Reconciled: no.", report)
        self.assertIn("Conclusión: N/D.", report)

    def test_valid_filtered_aggregate_uses_inclusive_limits(self):
        rows = [row(i, j) for i in range(14) for j in range(8)]
        pair(self.input, rows)
        path = self.input / "results.json"
        doc = json.loads(path.read_text())
        since, until = START + 7 * ev.DAY, START + 8 * ev.DAY
        selected = [r for r in rows if since <= r["opened_ms"] <= until]
        self.assertEqual(len(selected), 9)
        doc["cohort"].update(since_ms=since, until_ms=until)
        doc["cohort"]["config_groups"][0]["episodes"] = len(selected)
        doc["coverage"].update(episodes=len(selected), completado=len(selected))
        path.write_text(json.dumps(doc))
        self.assertTrue(ev.collect(self.input)[3])
        self.assertIn("Total: 112. Reconciled: sí.", self.render())
        for field, value in (("since_ms", "inválido"), ("since_ms", until + 1)):
            with self.subTest(value=value):
                invalid = json.loads(path.read_text())
                invalid["cohort"][field] = value
                self.assertFalse(ev.reconciles_snapshot(rows, invalid))

    def test_insufficient_sample_keeps_known_metrics(self):
        rows = [row(i, j, -0.4) for i in range(10) for j in range(3)][:-1]
        pair(self.input, rows)
        report = self.render()
        self.assertIn("| TP1 | 29 | 0 | 29 | 0 | -0.4 | 0 |", report)
        self.assertIn("| TP1 | -0.4 | [-0.4, -0.4] |", report)
        self.assertIn("Conclusión: muestra insuficiente.", report)

    def test_sensitivity_is_known_when_only_penalized_episodes_exist(self):
        pair(self.input, [row(0, j, category="no_verificable") for j in range(3)])
        report = self.render()
        self.assertIn("| TP1 | 0 | 0 | 0 | 0 | N/D | N/D |", report)
        self.assertIn("| TP1 | -1 | [-1, -1] |", report)
        self.assertIn("Conclusión: muestra insuficiente.", report)

    def test_each_policy_rejects_another_target_label(self):
        for name in ev.POLICIES:
            with self.subTest(policy=name):
                one = row(0, 0)
                one["policies"][name]["result"] = "TP2" if name == "tp1" else "TP1"
                counts, values, *_ = ev.policy([one], name)
                self.assertEqual(counts["target"], 0)
                self.assertEqual(values, [])
        rows = [row(i, j) for i in range(14) for j in range(8)]
        rows[0]["policies"]["tp1"]["result"] = "TP3"
        pair(self.input, rows)
        report = self.render()
        self.assertIn("TP1: 1", report)
        self.assertIn("| TP1 | 111 | 111 | 0 | 0 | 0.5 | N/D |", report)
        self.assertIn("Conclusión: N/D.", report)

    def test_empty_bootstrap_replicates_are_unknown_not_discarded(self):
        self.assertIsNone(ev.interval([[0.5] * 100] + [[]] * 9))
        rows = [row(0, j) for j in range(100)]
        rows += [row(i, 200, category="excluido_solape") for i in range(1, 10)]
        pair(self.input, rows)
        report = self.render()
        self.assertIn("Días UTC con episodios: 10", report)
        self.assertIn("algún remuestreo carece de denominador", report)
        self.assertIn("| TP1 | 100 | 100 | 0 | 0 | 0.5 | N/D |", report)
        self.assertIn("| TP1 | N/D |", report)
        self.assertIn("Conclusión: N/D.", report)
        self.assertNotIn("Conclusión: merece seguir observándose.", report)

    def test_unknown_configuration_blocks_directional_conclusion(self):
        rows = [row(i, j) for i in range(14) for j in range(8)]
        for entry in rows:
            for key in ev.CONFIG:
                entry[key] = None
        pair(self.input, rows)
        report = self.render()
        self.assertTrue(ev.collect(self.input)[3])
        self.assertIn("strategy_version=N/D", report)
        self.assertIn("configuración con campos desconocidos tampoco permite una conclusión direccional", report)
        self.assertIn("| TP1 | 112 | 112 | 0 | 0 | 0.5 | N/D |", report)
        self.assertIn("Conclusión: N/D.", report)

    def test_result_does_not_invent_terminal_cause(self):
        rows = [row(0, j, category="no_verificable") for j in range(3)]
        for entry, result in zip(rows, ("DATOS_INCOMPLETOS", "INVALIDA", "LEGACY_NO_VERIFICABLE")):
            entry.update(terminal_cause=None, result=result)
        pair(self.input, rows)
        report = self.render()
        self.assertIn("Por causa: N/D: 1, invalid: 1, legacy_unverified: 1", report)
        self.assertNotIn("Por causa: DATOS_INCOMPLETOS", report)


if __name__ == "__main__":
    unittest.main()
