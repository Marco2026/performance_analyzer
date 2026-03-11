"""
main.py — CLI entry point del Performance Analyzer.

Subcomandos:
    clockify   Analiza un CSV exportado de Clockify
    github     Analiza issues de un repositorio GitHub
    all        Ejecuta clockify + github en secuencia

Uso rápido:
    python main.py clockify --csv data/report.csv --weeks 5
    python main.py github --start 2026-03-05 --end 2026-03-12
    python main.py all --show
    python main.py --config mi_config.yaml github

Los argumentos CLI siempre tienen prioridad sobre config.yaml.
"""

import argparse
import sys

from core.config_loader import load_config
from clockify.analyzer import ClockifyAnalyzer
from github.analyzer import GitHubAnalyzer


# ─────────────────────────────────────────────────────────────────────────────
# Parser
# ─────────────────────────────────────────────────────────────────────────────

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="performance_analyzer",
        description="Analizador de rendimiento de equipo (Clockify + GitHub)",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        metavar="FILE",
        help="Ruta al fichero de configuración YAML (default: config.yaml)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # ── clockify ──────────────────────────────────────────────────────────
    clk = sub.add_parser("clockify", help="Analizar CSV de Clockify")
    clk.add_argument("--csv",    metavar="FILE", help="Ruta al CSV de Clockify")
    clk.add_argument("--weeks",  type=int,       help="Número de semanas del período")
    clk.add_argument("--output", metavar="DIR",  help="Directorio de salida")
    clk.add_argument("--show",   action="store_true", help="Mostrar gráficos interactivos")

    # ── github ────────────────────────────────────────────────────────────
    gh = sub.add_parser("github", help="Analizar issues de GitHub")
    gh.add_argument("--start",  metavar="DATE",  help="Fecha de inicio (YYYY-MM-DD)")
    gh.add_argument("--end",    metavar="DATE",  help="Fecha de fin   (YYYY-MM-DD)")
    gh.add_argument("--token",  metavar="TOKEN", help="GitHub personal access token")
    gh.add_argument("--owner",  metavar="OWNER", help="Propietario del repositorio")
    gh.add_argument("--repo",   metavar="REPO",  help="Nombre del repositorio")
    gh.add_argument("--output", metavar="DIR",   help="Directorio de salida")
    gh.add_argument("--show",   action="store_true", help="Mostrar gráficos interactivos")

    # ── all ───────────────────────────────────────────────────────────────
    all_ = sub.add_parser("all", help="Ejecutar clockify + github en secuencia")
    all_.add_argument("--csv",    metavar="FILE", help="Ruta al CSV de Clockify")
    all_.add_argument("--weeks",  type=int,       help="Número de semanas del período")
    all_.add_argument("--start",  metavar="DATE", help="Fecha de inicio (YYYY-MM-DD)")
    all_.add_argument("--end",    metavar="DATE", help="Fecha de fin   (YYYY-MM-DD)")
    all_.add_argument("--token",  metavar="TOKEN", help="GitHub personal access token")
    all_.add_argument("--owner",  metavar="OWNER", help="Propietario del repositorio")
    all_.add_argument("--repo",   metavar="REPO",  help="Nombre del repositorio")
    all_.add_argument("--output", metavar="DIR",  help="Directorio de salida")
    all_.add_argument("--show",   action="store_true", help="Mostrar gráficos interactivos")

    return parser


# ─────────────────────────────────────────────────────────────────────────────
# Overrides: CLI → config dict
# ─────────────────────────────────────────────────────────────────────────────

def _build_overrides(args: argparse.Namespace) -> dict:
    """Traduce los argumentos del CLI al formato de override para load_config."""
    overrides: dict = {}

    if getattr(args, "output", None):
        overrides["output_dir"] = args.output

    if getattr(args, "show", False):
        overrides.setdefault("charts", {})["show"] = True

    cmd = args.command

    if cmd in ("clockify", "all"):
        clk: dict = {}
        if getattr(args, "csv", None):
            clk["csv_path"] = args.csv
        if getattr(args, "weeks", None):
            clk["weeks"] = args.weeks
        if clk:
            overrides["clockify"] = clk

    if cmd in ("github", "all"):
        gh: dict = {}
        if getattr(args, "start", None):
            gh["start_date"] = args.start
        if getattr(args, "end", None):
            gh["end_date"] = args.end
        if getattr(args, "token", None):
            gh["token"] = args.token
        if getattr(args, "owner", None):
            gh["owner"] = args.owner
        if getattr(args, "repo", None):
            gh["repo"] = args.repo
        if gh:
            overrides["github"] = gh

    return overrides


# ─────────────────────────────────────────────────────────────────────────────
# Entrypoint
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    try:
        config = load_config(args.config, _build_overrides(args))
    except FileNotFoundError as exc:
        print(f"[!] {exc}", file=sys.stderr)
        sys.exit(1)

    errors = []

    if args.command in ("clockify", "all"):
        print("\n── Clockify Analyzer ──────────────────────────────")
        try:
            ClockifyAnalyzer(config).run()
        except Exception as exc:
            msg = f"[!] Error en Clockify: {exc}"
            print(msg, file=sys.stderr)
            errors.append(msg)

    if args.command in ("github", "all"):
        print("\n── GitHub Analyzer ─────────────────────────────────")
        try:
            GitHubAnalyzer(config).run()
        except Exception as exc:
            msg = f"[!] Error en GitHub: {exc}"
            print(msg, file=sys.stderr)
            errors.append(msg)

    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
