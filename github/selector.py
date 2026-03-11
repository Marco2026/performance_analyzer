"""
selector.py — Calcula métricas de rendimiento a partir de la lista de issues.

Si una issue tiene varios asignados, la duración se reparte a partes iguales.

Funciones:
    summary_per_user(issues) → dict[str, dict]
        {
            "usuario": {
                "num_issues": int,
                "avg_duration_days": float,
                "total_duration_days": float,
            },
            ...
        }
"""

from collections import defaultdict


def _build_user_map(issues: list[dict]) -> dict[str, list[float]]:
    """Devuelve {usuario: [duraciones_fraccionadas]}."""
    user_map: dict[str, list[float]] = defaultdict(list)
    for issue in issues:
        assignees = issue["assignees"]
        if not assignees:
            continue
        split = issue["duration_days"] / len(assignees)
        for login in assignees:
            user_map[login].append(split)
    return user_map


def summary_per_user(issues: list[dict]) -> dict[str, dict]:
    """
    Agrega métricas por usuario:
      - num_issues:          número de issues asignadas
      - avg_duration_days:   duración media en días (redondeada a 2 decimales)
      - total_duration_days: duración total acumulada en días (redondeada a 2 decimales)
    """
    user_map = _build_user_map(issues)
    result = {}
    for user, durations in user_map.items():
        n = len(durations)
        result[user] = {
            "num_issues":          n,
            "avg_duration_days":   round(sum(durations) / n, 2),
            "total_duration_days": round(sum(durations), 2),
        }
    return result
