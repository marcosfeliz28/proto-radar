"""Informe local de RDR-012. No importa el motor ni abre conexiones."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import random
import re
from statistics import mean
import tempfile

DAY = 86_400_000
SEED = 12012
REPLICATES = 10_000
CATEGORIES = ("en_curso", "recuperando", "vencido_pendiente", "completado",
              "no_verificable", "excluido_solape")
POLICIES = ("tp1", "tp2", "tp3")
CONFIG = ("strategy_version", "rr_target", "cost_pct", "track_hours")
CAUSES = ("recovery_deadline", "initial_source_limit", "initial_page_ceiling",
          "invalid", "legacy_unverified", "gap")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
ND = "N/D"


def int_ms(value):
    return type(value) is int and 0 <= value < 253_402_300_800_000


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def load(path):
    with path.open(encoding="utf-8") as file:
        obj = json.load(file)
    if not isinstance(obj, dict):
        raise ValueError("Se esperaba un objeto JSON.")
    return obj


def config(row):
    return tuple(row.get(key) if isinstance(row.get(key), str) or number(row.get(key))
                 else None for key in CONFIG)


def reconciles_snapshot(rows, result):
    """Contrasta el subconjunto del agregado, incluidos sus grupos congelados."""
    coverage, basis = result.get("coverage"), result.get("cohort")
    if (not isinstance(coverage, dict) or coverage.get("reconciled") is not True
            or not isinstance(basis, dict) or basis.get("basis") != "episodes_by_opened"):
        return False
    since, until = basis.get("since_ms"), basis.get("until_ms")
    if any(value is not None and not int_ms(value) for value in (since, until)):
        return False
    if since is not None and until is not None and since > until:
        return False
    selected = [row for row in rows if (since is None or row["opened_ms"] >= since)
                and (until is None or row["opened_ms"] <= until)]
    counts = Counter(row["category"] for row in selected)
    if (type(coverage.get("episodes")) is not int or coverage["episodes"] != len(selected)
            or any(type(coverage.get(key)) is not int or coverage[key] != counts[key]
                   for key in CATEGORIES)):
        return False
    actual = Counter(config(row) for row in selected)
    groups = basis.get("config_groups")
    if (not isinstance(groups, list) or type(basis.get("mixed_config")) is not bool
            or basis["mixed_config"] != (len(actual) > 1)):
        return False
    declared = {}
    for group in groups:
        if (not isinstance(group, dict) or not all(key in group for key in CONFIG)
                or type(group.get("episodes")) is not int or group["episodes"] < 1):
            return False
        key = config(group)
        if key in declared:
            return False
        declared[key] = group["episodes"]
    return declared == dict(actual)


def collect(directory):
    """Snapshots pareados; gana la última versión y no se suman cortes diarios."""
    snapshots = sorted({p.parent for name in ("episodes.json", "results.json")
                        for p in directory.rglob(name)})
    if not snapshots:
        raise ValueError("No hay snapshots episodes.json/results.json.")
    episodes = {}
    discarded = Counter()
    latest = None
    consistent = True
    for folder in snapshots:
        epath, rpath = folder / "episodes.json", folder / "results.json"
        if not (epath.is_file() and rpath.is_file()):
            consistent = False
            continue
        if not all(p.resolve().is_relative_to(directory) for p in (epath, rpath)):
            raise ValueError("Snapshot fuera del directorio de entrada.")
        edoc, rdoc = load(epath), load(rpath)
        modes = (edoc.get("data_mode"), rdoc.get("data_mode"))
        for mode in sorted({m if m in ("fixture", "simulated") else "desconocido"
                            for m in modes if m != "live"}):
            discarded[mode] += 1
        if modes != ("live", "live"):
            if "live" in modes:
                consistent = False
            continue
        stamp = edoc.get("generated_ms")
        if not int_ms(stamp) or not int_ms(rdoc.get("generated_ms")):
            consistent = False
            continue
        latest = max(latest if latest is not None else 0,
                     min(stamp, rdoc["generated_ms"]))
        rows = edoc.get("episodes")
        if not isinstance(rows, list) or edoc.get("total") != len(rows):
            consistent = False
        if not isinstance(rows, list):
            continue
        coverage = rdoc.get("coverage")
        if not isinstance(coverage, dict) or coverage.get("reconciled") is not True:
            consistent = False
        ids = set()
        accepted = []
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                    or not row["id"] or not int_ms(row.get("opened_ms"))
                    or row["opened_ms"] > stamp or row.get("category") not in CATEGORIES):
                consistent = False
                continue
            if row.get("data_mode", "live") != "live":
                mode = row["data_mode"]
                discarded[mode if mode in ("fixture", "simulated") else "desconocido"] += 1
                consistent = False
                continue
            key = row["id"]
            if key in ids:
                consistent = False
            ids.add(key)
            accepted.append(row)
            prev = episodes.get(key)
            if prev:
                if (prev[1]["opened_ms"] != row["opened_ms"]
                        or config(prev[1]) != config(row)
                        or prev[1].get("symbol") != row.get("symbol")):
                    consistent = False
                if prev[0] == stamp and prev[1] != row:
                    consistent = False
            if not prev or stamp > prev[0]:
                episodes[key] = stamp, row
        if len(ids) != edoc.get("total") or not reconciles_snapshot(accepted, rdoc):
            consistent = False
    return [episodes[key][1] for key in sorted(episodes)], discarded, latest, consistent


def percentiles(sample):
    if not sample:
        return None
    sample.sort()
    def quantile(fraction):
        index = (len(sample) - 1) * fraction
        lower, upper = math.floor(index), math.ceil(index)
        return sample[lower] + (sample[upper] - sample[lower]) * (index - lower)
    return quantile(0.025), quantile(0.975)


def interval(blocks):
    sums = [(len(values), math.fsum(values)) for values in blocks]
    rng = random.Random(SEED)
    output = []
    n_days = len(sums)
    for _ in range(REPLICATES):
        drawn = rng.choices(sums, k=n_days)
        count = sum(count for count, _ in drawn)
        # Una réplica vacía no tiene expectativa definida. Eliminarla
        # condicionaría el intervalo a haber elegido días con desenlace.
        if not count:
            return None
        output.append(math.fsum(total for _, total in drawn) / count)
    return percentiles(output)


def policy(rows, key):
    # Los días provienen de la cohorte completa, incluidos días sin net_r finito.
    blocks = {r["opened_ms"] // DAY: [] for r in rows}
    sensitive = {k: [] for k in blocks}
    outcomes = Counter()
    for row in rows:
        day = row["opened_ms"] // DAY
        if row["category"] in ("no_verificable", "vencido_pendiente"):
            sensitive[day].append(-1.0)
        if row["category"] != "completado":
            continue
        policies = row.get("policies")
        details = policies.get(key) if isinstance(policies, dict) else None
        if (not isinstance(details, dict) or not number(details.get("net_r"))
                or not int_ms(details.get("closed_ms")) or details["closed_ms"] < row["opened_ms"]):
            continue
        result = details.get("result")
        if result not in (key.upper(), "STOP", "EXPIRADA"):
            continue
        value = details["net_r"]
        outcomes["target" if result.startswith("TP") else result] += 1
        blocks[day].append(value)
        sensitive[day].append(value)
    values = [r for day in sorted(blocks) for r in blocks[day]]
    sens_values = [r for day in sorted(sensitive) for r in sensitive[day]]
    negative = -math.fsum(r for r in values if r < 0)
    return (outcomes, values, math.fsum(r for r in values if r > 0) / negative if negative else None,
            [blocks[k] for k in sorted(blocks)], [sensitive[k] for k in sorted(sensitive)], sens_values)


def formatted(value):
    if value is None:
        return ND
    formatted_value = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if formatted_value == "-0" else formatted_value


def formatted_interval(bounds):
    return ND if bounds is None else f"[{formatted(bounds[0])}, {formatted(bounds[1])}]"


def safe_label(value):
    if value is None:
        return ND
    value = re.sub(r"rentable|ganadora", ND, str(value), flags=re.IGNORECASE)
    return re.sub(r"[^\w .:/-]", " ", value)


def utc(ms):
    return (EPOCH + timedelta(milliseconds=ms)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def terminal_cause(row):
    cause = row.get("terminal_cause")
    if isinstance(cause, str) and cause in CAUSES:
        return cause
    result = row.get("result")
    if not isinstance(result, str):
        return ND
    return {"INVALIDA": "invalid", "LEGACY_NO_VERIFICABLE": "legacy_unverified"}.get(result, ND)


def downtime(path, start, end):
    """Opcional: paradas.json con intervals = [{start_ms,end_ms}, ...]."""
    if not path.exists() or start is None or end is None:
        return ND
    raw = load(path).get("intervals")
    if not isinstance(raw, list):
        raise ValueError("paradas.json requiere intervals.")
    merged = []
    for item in raw:
        if (not isinstance(item, dict) or not int_ms(item.get("start_ms"))
                or not int_ms(item.get("end_ms")) or item["start_ms"] >= item["end_ms"]):
            raise ValueError("Intervalo de parada inválido.")
        a, b = max(item["start_ms"], start), min(item["end_ms"], end)
        if a < b:
            merged.append((a, b))
    union = []
    for a, b in sorted(merged):
        if union and a <= union[-1][1]:
            union[-1] = union[-1][0], max(b, union[-1][1])
        else:
            union.append((a, b))
    by_day = Counter()
    for a, b in union:
        while a < b:
            day = a // DAY
            boundary = min(b, (day + 1) * DAY)
            by_day[day] += boundary - a
            a = boundary
    return "; ".join(f"{utc(day * DAY)[:10]}: {ms / 1000:g} s"
                     for day, ms in sorted(by_day.items())) or "ninguna registrada"


def build(directory, start=None):
    rows, discarded, latest, consistent = collect(directory)
    if start is not None and not int_ms(start):
        raise ValueError("Inicio UTC inválido.")
    if start is None and rows:
        raise ValueError("Para datos live se requiere --inicio-ms del arranque de RDR-014.")
    # Catorce días UTC completos: si el arranque fue a mitad de día, el primero
    # completo es el siguiente. Los episodios de la fracción inicial sí entran.
    end = ((start + DAY - 1) // DAY + 14) * DAY if start is not None else None
    if end is not None and not int_ms(end):
        raise ValueError("Fin de cohorte fuera del calendario.")
    rows = [r for r in rows if start is not None and start <= r["opened_ms"] < end]
    complete = end is not None and latest is not None and latest >= end
    groups = defaultdict(list)
    for row in rows:
        groups[config(row)].append(row)
    out = ["# Evaluación RDR-012", "", "Resultados modelados, sin ejecución real, sin "
           "deslizamiento real y con un solo periodo de mercado.", "",
           f"Cohorte: live; apertura UTC en [{utc(start)}, {utc(end)})." if end is not None
           else "Cohorte: live; límites UTC N/D.",
           "Snapshot de fin de ventana disponible: " + ("sí" if complete else "no."),
           "Exclusión: fixture y simulated no se incluyen en la cohorte."]
    if discarded:
        out.append("Entradas descartadas por modo: " + ", ".join(
            f"{key}: {n}" for key, n in sorted(discarded.items())) + ".")
    if len(groups) > 1:
        out.append("Configuraciones distintas: se informan por separado, sin sumarlas.")
    if not consistent:
        out.append("Advertencia: algún snapshot está incompleto, en conflicto o no reconcilia; "
                   "no se emite conclusión direccional.")
    out.append("Una configuración con campos desconocidos tampoco permite una conclusión direccional; "
               "las cifras conocidas se conservan.")
    stops = directory / "paradas.json"
    if stops.exists() and not stops.resolve().is_relative_to(directory):
        raise ValueError("Registro de paradas fuera del directorio de entrada.")
    stopped = downtime(stops, start, end)
    for key, group in sorted(groups.items(), key=lambda item: repr(item[0])) if groups else [(None, [])]:
        out.append("")
        out.append("## Configuración: " + (", ".join(
            f"{name}={safe_label(value)}" for name, value in zip(CONFIG, key))
            if key is not None else ND))
        categories = Counter(r["category"] for r in group)
        reconciled = consistent and sum(categories.values()) == len(group)
        causes = Counter(terminal_cause(r) for r in group
                         if r["category"] == "no_verificable")
        days = len({r["opened_ms"] // DAY for r in group})
        distinct = {r["symbol"] for r in group if isinstance(r.get("symbol"), str) and r["symbol"]}
        symbols = len(distinct) if all(isinstance(r.get("symbol"), str) and r["symbol"] for r in group) else ND
        insufficient = categories["completado"] < 30 or days < 10
        out.extend(["", "### 1. Cobertura", "",
                    f"Total: {len(group)}. Reconciled: {'sí' if reconciled else 'no'}.",
                    "; ".join(f"{cat}: {categories[cat]}" for cat in CATEGORIES) + ".",
                    f"Días con el radar parado y duración (UTC): {stopped}.",
                    "", "### 2. No verificables", "",
                    f"Tasa: {categories['no_verificable'] / len(group):.1%}." if group else "Tasa: N/D.",
                    "Por causa: " + (", ".join(f"{safe_label(k)}: {v}" for k, v in sorted(causes.items(), key=lambda a: str(a[0]))) or ND) + ".",
                    "", "### 3–4. Políticas de salida", "",
                    "TP1 es la política principal fijada antes de observar, no una selección por rendimiento.",
                    "", "| Política | Muestra | Objetivo | Stop | Vencidos | Expectativa neta (R, con costes) | Factor beneficio/pérdida |",
                    "|---|---:|---:|---:|---:|---:|---:|"])
        computed = {}
        for name in POLICIES:
            stats = policy(group, name)
            counts, values, factor, blocks, sens, sens_values = stats
            # El tamaño mínimo limita la conclusión, no las cifras observadas.
            ready = reconciled
            bounds = interval(blocks) if ready and values else None
            sens_ci = interval(sens) if ready and sens_values else None
            computed[name] = (len(values), bounds, sens_ci, mean(sens_values) if ready and sens_values else None)
            n = len(values)
            out.append(f"| {name.upper()} | {n} | {counts['target']} | {counts['STOP']} | {counts['EXPIRADA']} | "
                       f"{formatted(mean(values) if ready and values else None)} | "
                       f"{formatted(factor if ready else None)} |")
        gaps = [f"{name.upper()}: {categories['completado'] - computed[name][0]}"
                for name in POLICIES if categories["completado"] != computed[name][0]]
        if gaps:
            out += ["", "Completados sin desenlace válido y net_r finito en la política: " + ", ".join(gaps) + "."]
        out += ["", "### 5. Incertidumbre", "", f"Días UTC con episodios: {days}. Símbolos distintos: {symbols}.",
                f"IC del 95 %: remuestreo de días UTC; semilla {SEED}, {REPLICATES} réplicas.",
                "Un IC es N/D si faltan desenlaces, la entrada no reconcilia o algún remuestreo carece de denominador. "
                "Las réplicas sin denominador no se descartan silenciosamente.",
                "", "| Política | IC del 95 % de la expectativa neta (R) |", "|---|---|"]
        out += [f"| {name.upper()} | {formatted_interval(computed[name][1])} |" for name in POLICIES]
        out += ["", "### 6. Sensibilidad", "",
                "Se cuenta cada no verificable y cada vencido pendiente como −1 R, para cada política.",
                "", "| Política | Expectativa neta (R) | IC del 95 % (R) |", "|---|---|---|"]
        out += [f"| {name.upper()} | {formatted(computed[name][3])} | {formatted_interval(computed[name][2])} |"
                for name in POLICIES]
        n, ci, sensitivity, _ = computed["tp1"]
        conclusion = ND
        if insufficient:
            conclusion = "muestra insuficiente"
        elif (complete and reconciled and key is not None and all(v is not None for v in key)
              and n == categories["completado"] and ci is not None):
            if ci[1] < 0:
                conclusion = "la observación va en contra de la estrategia con esta configuración"
            elif ci[0] <= 0 <= ci[1]:
                conclusion = "no hay evidencia a favor ni en contra"
            elif ci[0] > 0 and n >= 100 and sensitivity is not None and sensitivity[0] > 0:
                conclusion = "merece seguir observándose"
        out += ["", f"Conclusión: {conclusion}."]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Informe offline RDR-012 desde snapshots JSON.")
    parser.add_argument("entrada", type=Path, help="Directorio con uno o más pares episodes.json/results.json.")
    parser.add_argument("salida", type=Path, help="Directorio existente; solo se crea informe.md dentro.")
    parser.add_argument("--inicio-ms", type=int, help="UTC Unix ms del arranque de RDR-014; requerido para live.")
    args = parser.parse_args(argv)
    try:
        source, destination = args.entrada.resolve(strict=True), args.salida.resolve(strict=True)
        if not source.is_dir() or not destination.is_dir():
            raise ValueError("Entrada y salida deben ser directorios.")
        data = build(source, args.inicio_ms).encode("utf-8")
        filename = destination / "informe.md"
        if filename.is_symlink() or filename.exists():
            raise ValueError("informe.md ya existe; usa un directorio de salida vacío.")
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=destination, delete=False) as f:
                temp = Path(f.name)
                f.write(data)
            os.link(temp, filename)
        finally:
            if temp is not None:
                temp.unlink()
    except (OSError, ValueError, OverflowError) as exc:
        parser.exit(2, f"Error: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
