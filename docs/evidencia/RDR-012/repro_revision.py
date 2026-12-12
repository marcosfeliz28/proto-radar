"""Reproducciones sintéticas antes/después; no lee RDR-014 ni usa red.

Ejecutar desde la raíz del repositorio:
  python3 -B docs/evidencia/RDR-012/repro_revision.py
Requiere el objeto Git de la entrega original para comparar su código exacto.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types

ROOT = Path(__file__).resolve().parents[3]
BASE = "06433b1fe37aabe0daa75ae19da01584c0a349dc"
sys.path.insert(0, str(ROOT / "app"))
from tools import evaluacion as current
from tests.test_evaluacion_rdr012 import pair, row, START


def original_module():
    source = subprocess.run(["git", "show", BASE + ":app/tools/evaluacion.py"],
                            cwd=ROOT, check=True, capture_output=True, text=True).stdout
    module = types.ModuleType("evaluacion_original_para_reproduccion")
    exec(compile(source, "evaluacion_original.py", "exec"), module.__dict__)
    return module


def capture(module, directory):
    report = module.build(directory, START)
    lines = report.splitlines()
    return {
        "consistent": module.collect(directory)[3],
        "groups": sum(line.startswith("## Configuración:") for line in lines),
        "coverage": [line for line in lines if line.startswith("Total:")],
        "tp1_rows": [line for line in lines if line.startswith("| TP1 |")],
        "causes": [line for line in lines if line.startswith("Por causa:")],
        "conclusions": [line for line in lines if line.startswith("Conclusión:")],
    }


def run():
    original = original_module()
    cases = {}
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary)
        large = [row(i, j) for i in range(14) for j in range(8)]

        def record(name, rows, mutate=None):
            pair(path, rows)
            result_path = path / "results.json"
            result = json.loads(result_path.read_text())
            if mutate:
                mutate(result)
                result_path.write_text(json.dumps(result))
            cases[name] = {"before": capture(original, path), "after": capture(current, path)}

        def conflicting(result):
            group = result["cohort"]["config_groups"][0]
            result["cohort"].update(mixed_config=True, config_groups=[
                dict(group, episodes=56), dict(group, strategy_version="otra-configuracion", episodes=56)])

        record("configuraciones_contradictorias", large, conflicting)

        def false_coverage(result):
            result["cohort"]["since_ms"] = START
            result["coverage"].update(episodes=999, completado=999)

        record("cobertura_filtrada_contradictoria", large, false_coverage)
        record("muestra_insuficiente_con_metricas_conocidas",
               [row(i, j, -0.4) for i in range(10) for j in range(3)][:-1])
        wrong_target = [row(i, j) for i in range(14) for j in range(8)]
        wrong_target[0]["policies"]["tp1"]["result"] = "TP3"
        record("objetivo_de_otra_politica", wrong_target)
        record("replicas_sin_denominador", [row(0, j) for j in range(100)] +
               [row(i, 200, category="excluido_solape") for i in range(1, 10)])
        unknown_config = [row(i, j) for i in range(14) for j in range(8)]
        for entry in unknown_config:
            entry.update(dict.fromkeys(current.CONFIG))
        record("configuracion_desconocida", unknown_config)
        causes = [row(0, j, category="no_verificable") for j in range(3)]
        for entry, result in zip(causes, ("DATOS_INCOMPLETOS", "INVALIDA", "LEGACY_NO_VERIFICABLE")):
            entry.update(terminal_cause=None, result=result)
        record("resultado_no_es_causa", causes)

    output = {
        "data_origin": "synthetic_test_only",
        "base_commit": BASE,
        "tested_evaluacion_sha256": hashlib.sha256((ROOT / "app/tools/evaluacion.py").read_bytes()).hexdigest(),
        "cases": cases,
    }
    destination = Path(__file__).with_name("reproducciones_revision.json")
    destination.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    run()
