# Performance Analyzer

Herramienta de análisis de rendimiento de equipo que combina dos fuentes de datos:
- **Clockify** — horas trabajadas por miembro a partir de un CSV exportado
- **GitHub Issues** — métricas de resolución de issues (cantidad, duración media y total) de un repositorio

Genera gráficos PNG y CSVs listos para incluir en informes de sprint.

---

## Requisitos

```bash
pip install -r requirements.txt
```

> El proyecto usa un entorno virtual en `venv/`. Actívalo con `source venv/bin/activate` antes de ejecutar.

---

## Configuración

Edita [`config.yaml`](config.yaml) para ajustar los parámetros. Es el único fichero que necesitas tocar para cambiar de sprint, repositorio o CSV.

```yaml
output_dir: output        # carpeta donde se guardan CSVs y PNGs

charts:
  save: true              # guardar gráficos como PNG
  show: false             # mostrar gráficos interactivos

clockify:
  csv_path: clockify_analyzer/data/clockify_detailed_report.csv
  weeks: 5                # semanas del período analizado
  names_file: names.yaml  # mapping nombre_clockify → nombre_real
  thresholds:
    ideal_hours_per_week: 10
    min_hours_per_week: 8

github:
  token: "${GITHUB_TOKEN}" # o ponlo directamente aquí
  owner: MiOrganizacion
  repo: MiRepositorio
  start_date: "2026-03-05"
  end_date:   "2026-03-12"
```

### Token de GitHub

Exporta tu token como variable de entorno (recomendado):

```bash
export GITHUB_TOKEN=ghp_xxxxxxxxxxxx
```

### Mapping de nombres (Clockify)

Edita [`clockify_names.yaml`](clockify_names.yaml) para traducir los nombres de usuario de Clockify a nombres reales y [`github_names.yaml`](github_names.yaml) para traducir los nombres de usuario de Github a nombres reales:

```yaml
john.doe@empresa.com: John Doe
jane_smith: Jane Smith
```

---

## Uso

```bash
# Analizar solo Clockify
python main.py clockify

# Analizar solo GitHub
python main.py github

# Ejecutar ambos en secuencia
python main.py all
```

### Overrides por CLI

Los argumentos de la CLI tienen prioridad sobre `config.yaml`:

```bash
# Clockify con CSV y semanas distintas
python main.py clockify --csv ruta/al/report.csv --weeks 3

# GitHub con fechas y repositorio distintos
python main.py github --start 2026-02-01 --end 2026-02-28 --owner OtraOrg --repo OtroRepo

# Mostrar gráficos interactivos en lugar de (o además de) guardarlos
python main.py all --show

# Usar un fichero de configuración alternativo
python main.py --config sprints/sprint2.yaml github

# Guardar la salida en un directorio específico
python main.py github --output output/sprint1
```

---

## Salida

Todos los ficheros se guardan en `output_dir` (por defecto `output/`):

| Fichero | Descripción |
|---|---|
| `clockify_hours_per_user.csv` | Horas totales por miembro |
| `clockify_total_hours.png` | Gráfico de horas acumuladas |
| `clockify_weekly_avg.png` | Gráfico de media semanal |
| `issues_detail.csv` | Detalle de cada issue (número, título, asignados, duración) |
| `issues_summary_per_user.csv` | Métricas agregadas por usuario |
| `issues_per_user.png` | Gráfico de issues por persona |
| `avg_duration_per_user.png` | Gráfico de duración media por persona |

---

## Estructura del proyecto

```
performance_analyzer/
├── config.yaml              # Configuración principal
├── names.yaml               # Mapping nombres Clockify → reales
├── main.py                  # CLI entry point
├── requirements.txt
│
├── core/
│   ├── base_analyzer.py     # Clase base (Template Method)
│   └── config_loader.py     # Carga YAML + merge con args CLI
│
├── clockify/
│   ├── loader.py            # Carga y prepara el CSV
│   ├── charts.py            # Gráficos de horas
│   └── analyzer.py          # Orquestador Clockify
│
└── github/
    ├── fetcher.py           # Descarga issues de la API de GitHub
    ├── selector.py          # Agrega métricas por usuario
    ├── charts.py            # Gráficos de issues
    └── analyzer.py          # Orquestador GitHub
```
