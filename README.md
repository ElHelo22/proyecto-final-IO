# Monitor de Congestión de Rutas Urbanas

Sistema desarrollado para analizar y pronosticar la congestión vehicular en rutas urbanas mediante el uso de **cadenas de Markov**, permitiendo registrar mediciones, consultar historiales, estimar probabilidades de transición y comparar escenarios de circulación.

## Integrantes del equipo

| N.º | Nombre completo |
|:---:|---|
| 1 | Apaza Mamani Helmer Rudel |
| 2 | Callisaya Lopez Naeli Daniela |
| 3 | Chavez Mamani Joel Alexis |
| 4 | Mamani Arias Karen Belen |
| 5 | Mamani Quispe Miguel Angel |
| 6 | Mendoza Paye Cristian Rodrigo |

## Descripción del proyecto

El sistema permite monitorear el comportamiento de la congestión vehicular en diferentes tramos y sentidos de circulación. Para ello, utiliza mediciones del tiempo de recorrido y las clasifica en tres estados:

| Estado | Clasificación | Tiempo de recorrido |
|:---:|---|---|
| L | Fluido | Hasta 5 minutos |
| M | Moderado | Más de 5 y hasta 10 minutos |
| C | Congestionado | Más de 10 minutos |

Las mediciones se registran en intervalos de 15 minutos. Mediante cadenas de Markov, el sistema calcula las probabilidades de transición entre estados y permite realizar proyecciones para anticipar posibles condiciones de circulación.

## Funcionalidades principales

- **Gestión de mediciones:** registrar, consultar, editar y eliminar mediciones de los tramos viales.
- **Historial de congestión:** visualizar las mediciones y clasificaciones por tramo, sentido, jornada y franja horaria.
- **Pronóstico:** proyectar la evolución de los estados de congestión mediante matrices de transición.
- **Estimación histórica:** calcular matrices de transición a partir de las mediciones registradas.
- **Alertas:** identificar probabilidades de congestión que superen un umbral configurable.
- **Comparación de tramos:** analizar dos tramos utilizando el mismo horizonte de proyección.
- **Escenarios:** modificar matrices de transición, guardar escenarios y comparar sus resultados.
- **Distribución estacionaria:** analizar el comportamiento de largo plazo de la cadena de Markov.
- **Configuración:** ajustar el umbral de alertas y la duración de las franjas horarias.

## Modelo matemático

El sistema utiliza una matriz de transición base:

\[
P =
\begin{pmatrix}
0.72 & 0.23 & 0.05\\
0.20 & 0.58 & 0.22\\
0.08 & 0.32 & 0.60
\end{pmatrix}
\]

El orden de los estados es L, M y C, tanto en filas como en columnas.

Las proyecciones se realizan mediante:

\[
v_h = v_0 P^h
\]

Donde:

- \(v_0\): distribución inicial de los estados.
- \(P\): matriz de transición.
- \(h\): número de intervalos proyectados.
- \(v_h\): distribución de probabilidades resultante.

## Tecnologías utilizadas

- **Python:** lenguaje de programación principal.
- **Streamlit:** desarrollo de la interfaz web.
- **SQLite:** almacenamiento de mediciones, escenarios y configuraciones.
- **NumPy:** operaciones y cálculos matemáticos.
- **Pandas:** procesamiento y organización de datos.
- **Plotly:** visualización de gráficos.
- **Pytest:** ejecución de pruebas automatizadas.

## Estructura del proyecto

```text
proyecto-final-IO/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── core/
│   ├── markov.py
│   ├── validation.py
│   ├── transitions.py
│   ├── projections.py
│   └── stationary.py
│
├── database/
│   ├── connection.py
│   ├── schema.py
│   ├── initialize.py
│   └── repositories.py
│
├── services/
│   ├── measurements.py
│   ├── scenarios.py
│   ├── settings.py
│   ├── analysis.py
│   └── exceptions.py
│
├── pages/
│   ├── 1_Mediciones.py
│   ├── 2_Historial.py
│   ├── 3_Pronostico.py
│   ├── 4_Comparacion.py
│   ├── 5_Escenarios.py
│   └── 6_Configuracion.py
│
├── ui/
│
├── data/
│   └── demo.csv
│
└── tests/
```

*La estructura anterior representa los componentes principales del proyecto; pueden existir otros archivos y subdirectorios.*

## Instalación y ejecución

### Requisitos previos

- Python 3.10 o superior.
- Git.
- Conexión a Internet para instalar las dependencias.

### 1. Clonar el repositorio

```bash
git clone URL_DEL_REPOSITORIO
```

Ingresar a la carpeta:

```bash
cd proyecto-final-IO
```

### 2. Crear el entorno virtual

**Windows:**

```powershell
py -m venv .venv
```

**Debian / Linux:**

```bash
python3 -m venv .venv
```

### 3. Activar el entorno virtual

**Windows (PowerShell):**

```powershell
.\.venv\Scripts\Activate.ps1
```

Si PowerShell bloquea la ejecución de scripts, habilitarla únicamente para la terminal actual:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Después, activar nuevamente el entorno virtual.

**Debian / Linux:**

```bash
source .venv/bin/activate
```

### 4. Instalar las dependencias

Con el entorno virtual activado:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Inicializar la base de datos

```bash
python -m database.initialize
```

### 6. Ejecutar la aplicación

```bash
python -m streamlit run app.py
```

Una vez iniciado el servidor, abrir el siguiente enlace en el navegador:

```text
http://localhost:8501
```

## Ejecución de pruebas

Para ejecutar las pruebas automatizadas del proyecto:

```bash
python -m pytest -v
```

Las pruebas permiten verificar el funcionamiento del motor matemático, las validaciones, las transiciones, las proyecciones, la persistencia, los servicios y la interfaz.

## Consideraciones

- Los intervalos de medición son de 15 minutos.
- Las mediciones deben pertenecer al mismo tramo, sentido, jornada y franja para formar transiciones históricas.
- Los intervalos faltantes no generan transiciones directas.
- Los datos de demostración son sintéticos y no representan mediciones reales de tráfico.
- Las proyecciones representan resultados probabilísticos del modelo y no valores observados.
- La base de datos SQLite se inicializa localmente en cada instalación.

## Objetivo académico

Este proyecto tiene como finalidad aplicar los conceptos de cadenas de Markov en el análisis de sistemas de transporte urbano, utilizando datos de tiempos de recorrido para estimar cambios entre estados de circulación y evaluar posibles alternativas de mejora.

---

**Proyecto académico – Investigación Operativa II**

**Equipo 09 – Monitor de Congestión de Rutas Urbanas**
