# Performance Analyzer

Herramienta web para analizar actividad de equipo con dos fuentes:
- Clockify: horas trabajadas por miembro desde CSV.
- GitHub Issues: métricas de tiempo, story points, visualización de issues y desviación temporal por issue.

Genera PNG y CSV por ejecución, con galería de gráficas guardadas y descargas individuales o en ZIP.

## Requisitos

```bash
pip install -r requirements.txt
```

Para estilos frontend (Tailwind CSS), también necesitas Node.js 18+ y npm.

```bash
npm install
```

Comandos de estilos:

```bash
# Build minificado para desarrollo/entrega
npm run tailwind:build

# Modo watch mientras editas plantillas o input.css
npm run tailwind:watch
```

## Uso web (Django)

### 1) Inicializar base de datos

```bash
cd performance_analyzer
python3 manage.py migrate
```

### 2) Levantar servidor

```bash
cd performance_analyzer
python3 manage.py runserver
```

Si estás tocando estilos, ejecuta en otra terminal:

```bash
npm run tailwind:watch
```

### 3) Abrir interfaz

Accede a http://127.0.0.1:8000/.

Navegación lateral:
- Clockify
- GitHub (desplegable)
  - Cálculos de tiempo
  - Cálculos de story points
  - Desviación por fecha objetivo
  - Issues activas/filtradas
- Historial
- Gráficas generadas

## Configuración

### YAML de nombres por UI

En Clockify y GitHub (tiempo/story points) debes subir un YAML para mapear usuario -> nombre visible.

El YAML subido se usa solo durante esa ejecución y no se guarda en base de datos.

Ejemplo:

```yaml
john.doe: John Doe
jane_smith: Jane Smith
```

### Parámetros de GitHub

- El token se introduce por ejecución y no se persiste.
- Rango de fechas opcional en análisis de tiempo/story points.
- Personalización de cada gráfica separada por bloques (una sección por gráfica).

## Funcionalidades GitHub

### Cálculos de tiempo

Genera:
- `issues_per_user.png`
- `avg_duration_per_user.png`

Exporta:
- `issues_detail.csv`
- `issues_summary_per_user.csv`

### Cálculos de story points

Lee story points desde labels con formato `sp:x` (por ejemplo, `sp:3`).

Reglas:
- Asignados: suma de SP repartidos entre assignees.
- Completados: suma de SP de issues cerradas, repartidos entre assignees.

Genera:
- `story_points_assigned_per_user.png`
- `story_points_completed_per_user.png`

Exporta:
- `issues_story_points_summary_per_user.csv`

### Visualizador de issues

Consulta issues con filtros opcionales:
- abiertas desde una fecha
- cerradas antes de otra fecha

Muestra:
- ID
- Título
- Story points (si existe)
- Estado

### Desviación por fecha objetivo

Permite introducir varias filas `issue_id + fecha objetivo` y devuelve:
- fecha real de cierre (si existe)
- desviación en días respecto a la fecha objetivo
- estado (`open`, `completed`, `failed`)

Reglas de estado:
- `open`: la issue existe pero sigue abierta
- `completed`: se cerró antes de la fecha objetivo (`desviación < 0`)
- `failed`: se cerró en o después de la fecha objetivo (`desviación >= 0`)

Además genera 3 gráficas (sobre issues cerradas):
- Pie chart: `Completed vs Failed`
- Scatter: `fecha real de cierre` vs `fecha objetivo` con diagonal `y = x`
- Gráfica combinada: pie + scatter en una sola imagen

El scatter admite límites opcionales (`fecha mínima` y `fecha máxima`) aplicados de forma común a ambos ejes.
Si no se proporcionan, se autoajustan los ejes con el mismo rango temporal en X e Y.

## Salida por job

Todos los ficheros se guardan por job en `performance_analyzer/media/results/job_<id>/`.

Archivos habituales:
- `clockify_hours_per_user.csv`
- `clockify_total_hours.png`
- `clockify_weekly_avg.png`
- `issues_detail.csv`
- `issues_summary_per_user.csv`
- `issues_story_points_summary_per_user.csv`
- `issues_per_user.png`
- `avg_duration_per_user.png`
- `story_points_assigned_per_user.png`
- `story_points_completed_per_user.png`

## Galería y descargas

- Cada gráfica tiene botón para añadirla a Gráficas generadas.
- En Gráficas generadas se pueden quitar gráficas guardadas.
- Cada gráfica puede descargarse individualmente.
- Descargar todas crea ZIP solo con gráficas guardadas en la galería.
