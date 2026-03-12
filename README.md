# Performance Analyzer

Herramienta de análisis de rendimiento de equipo que combina dos fuentes de datos:
- **Clockify** — horas trabajadas por miembro a partir de un CSV exportado
- **GitHub Issues** — métricas de resolución de issues (cantidad, duración media y total) de un repositorio

Genera gráficos PNG y CSVs listos para incluir en informes de sprint.

Ahora incluye una interfaz web en Django para lanzar tareas de Clockify y GitHub sin usar CLI.

---

## Requisitos

```bash
pip install -r requirements.txt
```

> El proyecto usa un entorno virtual en `venv/`. Actívalo con `source venv/bin/activate` antes de ejecutar.

---

## Uso web (Django)

### 1) Inicializar base de datos

```bash
cd performance_analyzer
python manage.py migrate
```

### 2) Levantar servidor

```bash
cd performance_analyzer
python manage.py runserver
```

### 3) Abrir interfaz

Accede a `http://127.0.0.1:8000/`.

En la UI encontrarás:
- Formulario Clockify: CSV, semanas, nombres y umbrales.
- Formulario GitHub: token por ejecución, owner, repo y rango de fechas.
- Formulario combinado Clockify + GitHub.
- Historial de ejecuciones con estado (`pending`, `running`, `completed`, `failed`).
- Vista de detalle con previsualización de CSV, gráficas embebidas y descargas.

Los resultados se guardan por ejecución en `performance_analyzer/media/results/job_<id>/`.

---

## Configuración

La configuracion principal ya se proporciona en los formularios de la interfaz Django.

### Parametros de GitHub

El token se introduce por ejecucion en el formulario y no se persiste en base de datos.

### Mapping de nombres (Clockify)

Edita `clockify_names.yaml` para traducir los nombres de usuario de Clockify a nombres reales y `github_names.yaml` para traducir los nombres de usuario de GitHub a nombres reales:

```yaml
john.doe@empresa.com: John Doe
jane_smith: Jane Smith
```

---

## Salida

Todos los ficheros se guardan por job dentro de `performance_analyzer/media/results/job_<id>/`:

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
├── requirements.txt
│
├── clockify_names.yaml       # Mapping nombres Clockify → reales
├── github_names.yaml         # Mapping nombres GitHub → reales
└── performance_analyzer/
  ├── manage.py
  ├── media/                # resultados y uploads
  └── analyzer_app/
    ├── models.py         # jobs e historial
    ├── services.py       # ejecucion de analisis
    ├── forms.py          # formularios web
    ├── views.py          # vistas y endpoints
    └── logic/
      ├── common/base_analyzer.py
      ├── clockify/     # logica completa clockify
      └── github/       # logica completa github
```
