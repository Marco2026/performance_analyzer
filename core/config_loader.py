"""
config_loader.py — Carga y fusiona la configuración del analizador.

Flujo:
    1. Lee config.yaml (o el fichero indicado)
    2. Expande variables de entorno: ${VAR} → os.environ["VAR"]
    3. Aplica encima los overrides del CLI (deep merge)

Función principal:
    load_config(config_path, cli_overrides) → dict
"""

import os
import re
from pathlib import Path

import yaml

_ENV_VAR_RE = re.compile(r"\$\{([^}]+)\}")


def _expand_env_vars(value):
    """Expande ${VAR} en strings; recorre dicts y listas recursivamente."""
    if isinstance(value, str):
        return _ENV_VAR_RE.sub(
            lambda m: os.environ.get(m.group(1), m.group(0)), value
        )
    if isinstance(value, dict):
        return {k: _expand_env_vars(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env_vars(item) for item in value]
    return value


def _deep_merge(base: dict, overrides: dict) -> dict:
    """Fusiona overrides sobre base recursivamente (overrides tiene prioridad)."""
    result = dict(base)
    for key, value in overrides.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(config_path: str = "config.yaml", cli_overrides: dict | None = None) -> dict:
    """
    Carga el fichero YAML de configuración, expande variables de entorno
    y aplica encima los overrides del CLI.

    Args:
        config_path:   Ruta al fichero YAML (default: config.yaml).
        cli_overrides: Dict con valores que sobreescriben la config.

    Returns:
        Dict de configuración final listo para usar.
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Fichero de configuración no encontrado: {config_path}")

    with open(path, encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    config = _expand_env_vars(config)

    if cli_overrides:
        config = _deep_merge(config, cli_overrides)

    return config
