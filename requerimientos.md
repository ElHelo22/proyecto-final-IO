# Monitor de Congestión de Rutas Urbanas — Equipo 09
## Especificación de requerimientos corregida

## 1. Contexto

Proyecto académico de Investigación Operativa II. El sistema registra mediciones de congestión de tramos viales, construye y consulta cadenas de Markov, proyecta estados, compara escenarios y apoya el seguimiento de rutas alternativas.

**Datos sintéticos:** se permiten datos simulados, pero deben identificarse claramente como sintéticos. El origen de los datos (sintético o real anonimizado) debe declararse en el README y en la pantalla **Acerca de**.

## 2. Stack tecnológico

- Python
- Streamlit
- NumPy
- Pandas
- Plotly
- SQLite
- pytest

La aplicación será local, sencilla de ejecutar y adecuada para una demostración universitaria. Evitar arquitecturas innecesariamente complejas.

## 3. Modelo del problema

### 3.1 Entidad y periodo

La entidad observada es un **tramo vial en un sentido**. Cada paso del modelo corresponde a **15 minutos**.

Una medición incluye: identificador del tramo, nombre o descripción, sentido, fecha, inicio del intervalo, tiempo de recorrido en minutos, franja horaria y estado clasificado.

### 3.2 Jornada, franja horaria y unicidad

- **Jornada:** fecha calendario (`YYYY-MM-DD`).
- **Franja horaria:** bloque de **1 hora**, identificado por su hora de inicio (`00` a `23`). Es configurable en el código; por defecto es 1 hora.
- **Inicio del intervalo:** marca de 15 minutos dentro de la franja (`HH:00`, `HH:15`, `HH:30`, `HH:45`). La franja corresponde a la hora de inicio del intervalo.
- **Clave única:** `(tramo_id, sentido, fecha, inicio_intervalo)`. Se rechazan duplicados sobre esta clave.
- La cadena se construye para cada combinación `(tramo, sentido, fecha, franja)`, encadenando únicamente observaciones consecutivas de 15 minutos dentro de esa misma jornada y franja.
- Para estimar una matriz agregada de una franja (por ejemplo, todos los registros de las 08:00 de varios días), se suman los conteos de transiciones válidas calculadas independientemente en cada jornada. **Nunca se conectan observaciones de jornadas diferentes ni se crea una transición entre el último intervalo de un día y el primero de otro.**
- Si falta un intervalo intermedio, se omite ese salto; no se conectan los registros saltando el hueco.

Una franja de una hora contiene hasta cuatro mediciones (`HH:00`, `HH:15`, `HH:30`, `HH:45`) y, si están todas presentes, genera **tres transiciones**: `HH:00→HH:15`, `HH:15→HH:30` y `HH:30→HH:45`. Cuatro mediciones no equivalen a cuatro transiciones.

### 3.3 Estados

El orden de estados es **L, M, C** y debe conservarse en matrices, cálculos y visualizaciones.

| Estado | Descripción | Regla |
|---|---|---|
| L | Fluido | Tiempo de recorrido ≤ 5 minutos |
| M | Moderado | Tiempo > 5 y ≤ 10 minutos |
| C | Congestionado | Tiempo > 10 minutos |

Los tiempos de recorrido deben ser estrictamente positivos.

### 3.4 Ausencia de estados absorbentes

El modelo del Equipo 09 **no define estados absorbentes**. L, M y C representan niveles de congestión que pueden cambiar entre intervalos. Por este motivo, no se implementan los cálculos de matriz fundamental `N = (I - Q)⁻¹`, matriz de absorción `B = NR` ni tiempos esperados de absorción `t = N1`. Justificarlo en **Acerca de** y en el README: esos cálculos corresponden cuando existen estados absorbentes y la ficha los exige cuando corresponda.

### 3.5 Justificación y limitaciones

Documentar en README y **Acerca de**:

- El estado L/M/C resume el nivel de congestión del tramo en el intervalo. El tiempo exacto se transforma en una categoría porque el análisis se basa en umbrales y comparación de rutas.
- Se asumen probabilidades constantes durante el horizonte: la matriz no cambia por hora, clima, incidentes ni día de la semana. Esto puede sobreestimar o subestimar la congestión real en horas pico o eventos atípicos.
- La proyección representa un **comportamiento esperado según el modelo**, no una medición real ni una predicción garantizada.

## 4. Matriz de transición base

Filas = estado de origen; columnas = estado de destino. Orden L, M, C.

\[
P_{base}=\begin{pmatrix}
0.72&0.23&0.05\\
0.20&0.58&0.22\\
0.08&0.32&0.60
\end{pmatrix}
\]

La matriz base debe conservarse y no sobrescribirse al crear escenarios. Cada escenario editado se guarda como copia independiente.

### 4.1 Tolerancias numéricas

Definir las tolerancias en un único lugar, preferentemente `core/validation.py`, y documentarlas en README:

- Suma de filas de matrices y de `v0`: `1e-9`.
- Verificación de `πP = π`: `1e-9` en norma infinito.
- Comparación numérica de convergencia de proyecciones: `1e-6`.

La tolerancia de convergencia es un criterio numérico complementario; por sí sola no demuestra matemáticamente que la cadena converge.

## 5. Requerimientos funcionales

### RF-01. Registro y consulta de mediciones

Registrar, consultar, editar y eliminar mediciones de tramos. Identificar tramo, sentido, jornada, inicio de intervalo, franja y tiempo de recorrido. Rechazar duplicados sobre `(tramo_id, sentido, fecha, inicio_intervalo)`.

### RF-02. Clasificación automática

Clasificar automáticamente el tiempo de recorrido en L, M o C según la sección 3.3. Rechazar tiempos no positivos.

### RF-03. Consulta histórica y filtros

Consultar el historial y filtrar por tramo, sentido, fecha, jornada y franja horaria. Mostrar la clasificación de cada medición.

### RF-04. Matriz base

Permitir consultar la matriz de transición base precargada, respetando el orden L, M, C.

### RF-05. Matriz estimada a partir del historial

Estimar probabilidades a partir de mediciones históricas válidas. Mostrar los conteos `nᵢⱼ` y el cálculo:

\[
p_{ij}=\frac{n_{ij}}{\sum_j n_{ij}}
\]

Contar transiciones entre periodos consecutivos de una misma entidad, respetando jornada y franja. Si falta un periodo intermedio, omitir ese salto. Al agregar varios días para una misma franja, sumar los conteos de las transiciones válidas calculadas independientemente en cada jornada; no crear transiciones entre jornadas.

Si una fila no tiene observaciones salientes, señalarlo y permitir utilizar la fila correspondiente de la matriz base como respaldo, identificando claramente su origen, o dejar el cálculo pendiente. No presentar una fila de respaldo como estimación histórica.

### RF-06. Proyección

Permitir seleccionar una matriz (base, estimada o de escenario), un vector inicial y un horizonte entero `h ≥ 0`. Calcular:

\[
v_h=v_0P^h
\]

Mostrar una tabla de evolución desde el periodo cero hasta el horizonte. Distinguir probabilidades, conteos observados y valores esperados.

**Modos de `v0` (elegir uno por ejecución):**

1. **Estado único:** vector con 1 en un estado y 0 en los demás.
2. **Distribución:** ingresada por el usuario, no negativa y con suma 1 (tolerancia `1e-9`).
3. **Conteo de tramos:** conteos enteros ≥ 0. Normalizar dividiendo por el total, proyectar y reescalar por ese total para reportar **conteos esperados**. Mostrar explícitamente la diferencia entre probabilidad y conteo esperado. No permitir total inicial cero.

**Interpretación temporal:** `h=4` representa cuatro transiciones de 15 minutos, equivalentes a 60 minutos. Si el inicio es 08:00:

| Tiempo | Resultado |
|---|---|
| 08:00 | `v0`, estado inicial |
| 08:15 | `v1` |
| 08:30 | `v2` |
| 08:45 | `v3` |
| 09:00 | `v4` |

Son cuatro transiciones y cinco distribuciones mostradas al incluir el instante inicial. No confundir cuatro mediciones con cuatro transiciones.

### RF-06b. Pronóstico por intervalo y umbral de alerta

Para un tramo y sentido seleccionados, mostrar el pronóstico por cada intervalo del horizonte (probabilidades de L, M y C). Permitir configurar un umbral `u ∈ (0,1]` para la probabilidad de C. Cuando `P(C en el paso h) > u`, mostrar un aviso visual en tabla y gráfico. Guardar el umbral dentro del escenario para recuperarlo al volver a abrirlo.

### RF-07. Comparación de escenarios

Conservar la matriz base y permitir compararla con un escenario editado usando el mismo vector inicial y horizonte. Permitir transferir probabilidades entre transiciones de una misma fila, restando de una transición y sumando a otra. Mostrar ambas matrices, resultados y diferencias de indicadores. Validar probabilidades en `[0,1]` y suma de cada fila igual a 1 con tolerancia `1e-9`.

### RF-07b. Comparación entre tramos (rutas alternativas)

Permitir seleccionar dos o más tramos y compararlos con el mismo horizonte y distribución inicial. Para cada tramo mostrar:

- Proyección de la probabilidad de C en el horizonte.
- Proporción estacionaria de congestión (`π_C`) bajo la matriz seleccionada para ese tramo, si es matemáticamente aplicable.
- Diferencia entre los tramos comparados.

Indicar qué matriz se utiliza para cada tramo y si procede de datos históricos, de la matriz base o de una combinación con filas de respaldo. Esta vista sustenta la explicación de la utilidad de monitorizar rutas alternativas.

### RF-08. Distribución estacionaria y análisis de largo plazo

Calcular una distribución estacionaria `π` que cumpla:

\[
\pi P=\pi,\qquad \sum_i\pi_i=1
\]

Comprobar componentes no negativos, suma 1 y que la ecuación se satisfaga dentro de `1e-9`.

Distinguir estas propiedades:

- Para una cadena finita e irreducible existe una distribución estacionaria única.
- Si además es aperiódica, las distribuciones proyectadas convergen hacia ella desde cualquier estado inicial.
- Si no se cumplen las condiciones, explicar la situación y no afirmar unicidad o convergencia general sin justificación.

Para la matriz base y matrices editadas, evaluar irreducibilidad y aperiodicidad antes de afirmar convergencia. Si no se pueden sostener esas propiedades, explicarlo en pantalla y mantener disponible la proyección a horizonte fijo.

La comprobación numérica con tolerancia `1e-6` es evidencia computacional complementaria, no sustituto de la justificación matemática. Reportar la proporción estacionaria de congestión `π_C` cuando la distribución estacionaria sea válida.

### RF-09. Persistencia

Guardar mediciones, tramos, escenarios y datos necesarios para reabrir y consultar el sistema después de cerrar la aplicación. Cada escenario debe incluir como mínimo nombre, descripción, matriz, vector inicial y modo de inicialización, horizonte, umbral de alerta, fecha de creación/modificación y tramos analizados cuando corresponda. La matriz base debe permanecer intacta.

### RF-10. Dashboard y visualización

Mostrar indicadores y gráficas para analizar estados, historial, proyecciones y escenarios. Identificar el origen de los datos y no presentar datos sintéticos como reales.

### RF-11. Datos de demostración

Incluir historial sintético claramente identificado, suficiente para demostrar registro, estimación de transiciones, proyección y comparación. Debe incluir al menos dos tramos alternativos, varios días y varias franjas, con observaciones consecutivas de 15 minutos dentro de cada franja. Los datos deben respetar la clave de unicidad y no contener duplicados.

### RF-12. Trazabilidad para defensa

Permitir ubicar en el código la lógica que produce cada indicador. Implementar:

- `docs/architecture.md` con mapeo **indicador → función/módulo** (por ejemplo: probabilidad de C al paso h → `core/projections.py::project_distribution`).
- En **Acerca de**, una tabla con ese mapeo y las fórmulas utilizadas.

## 6. Demostración obligatoria

1. Partir del estado C, con probabilidad 1 en C.
2. Proyectar cuatro transiciones, equivalentes a 60 minutos (`h=4`).
3. Crear un escenario que traslade 12 puntos porcentuales de C→C a C→M: reducir C→C en `0.12` y aumentar C→M en `0.12`.
4. Mantener las demás probabilidades sin cambios y comprobar que la fila C siga sumando 1.
5. Comparar matriz base y modificada con el mismo vector inicial y horizonte.
6. Comparar indicadores y resultados.
7. Comparar al menos dos tramos alternativos al mismo horizonte, mostrando probabilidad de C y proporción estacionaria de congestión cuando sea aplicable.
8. Explicar la utilidad de los resultados para monitorear rutas alternativas, utilizando los números obtenidos.

El escenario no debe modificar la matriz base ni producir probabilidades fuera de `[0,1]`.

## 7. Requerimientos de validación

- Tiempo de recorrido estrictamente positivo.
- Estado válido (L, M o C).
- Horizonte entero no negativo.
- Matrices de dimensión 3×3.
- Probabilidades entre 0 y 1.
- Suma de cada fila igual a 1 dentro de `1e-9`.
- Distribución inicial de dimensión correcta, no negativa y con suma 1 dentro de `1e-9`, o conteo normalizable con total positivo.
- Rechazar duplicados sobre `(tramo_id, sentido, fecha, inicio_intervalo)`.
- Contar transiciones solo entre observaciones consecutivas válidas.
- No mezclar jornadas ni franjas al construir transiciones. Para análisis agregados, sumar conteos de jornadas independientes sin conectarlas.
- Verificar alineación de intervalos a marcas de 15 minutos y coherencia con la franja.
- Mostrar mensajes de error claros.
- Documentar tolerancias.
- Verificar que las modificaciones de escenarios mantengan la matriz válida.

## 8. Requisitos de calidad y diseño

- Separar interfaz, lógica matemática, servicios, persistencia y validación.
- Evitar concentrar toda la lógica en un único archivo.
- Mantener nombres y etiquetas en español.
- Interfaz intuitiva y consistente.
- Mostrar fórmulas y procedencia de resultados.
- No presentar proyecciones como mediciones reales.
- Ejecución local mediante instrucciones claras.
- Lógica matemática verificable con pruebas automatizadas.
- Resultados reproducibles con los mismos datos y parámetros.

## 9. Arquitectura inicial sugerida

```text
MonitorCongestionEquipo9/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── data/
│   └── demo.csv
├── database/
│   ├── connection.py
│   └── schema.py
├── core/
│   ├── markov.py
│   ├── transitions.py
│   ├── projections.py
│   ├── stationary.py
│   └── validation.py
├── services/
│   ├── measurements.py
│   ├── scenarios.py
│   └── analysis.py
├── pages/
│   ├── dashboard.py
│   ├── measurements.py
│   ├── routes.py
│   ├── projections.py
│   ├── scenarios.py
│   └── about.py
├── tests/
│   ├── test_markov.py
│   ├── test_projections.py
│   ├── test_stationary.py
│   ├── test_transitions.py
│   └── test_validation.py
└── docs/
    └── architecture.md
```

La estructura es una propuesta inicial. Cualquier cambio deberá justificarse y conservar la separación de responsabilidades.

## 10. Pruebas

### 10.1 Matemáticas

- Verificar los valores de la matriz base y que sus filas sumen 1.
- Probar `v0 P`, varios horizontes y `h=0`.
- Verificar que `h=4` representa cuatro transiciones y que la tabla incluye `v0` a `v4`.
- Verificar conteos y estimación de probabilidades con un conjunto pequeño calculado manualmente.
- Verificar `πP ≈ π` y `Σπᵢ ≈ 1`.
- Probar matrices para las que no corresponda afirmar convergencia general.

### 10.2 Registros y transiciones

- Registro, edición y eliminación.
- Clasificación en límites de 5 y 10 minutos y valores superiores.
- Rechazo de tiempos no positivos.
- Validación de intervalos alineados a 15 minutos.
- Transiciones consecutivas y permanencias en el mismo estado.
- Exclusión de transiciones cuando falta un intervalo.
- Exclusión de transiciones entre días o franjas.
- Agregación de conteos de varios días sin conectar jornadas.
- Manejo de filas sin transiciones salientes y detección de duplicados.

### 10.3 Escenarios y validaciones

- Crear, guardar y reabrir un escenario con sus parámetros.
- Aplicar el cambio de 12 puntos porcentuales de C→C a C→M.
- Comprobar que la matriz base no se modifica.
- Comparar escenarios con el mismo vector inicial y horizonte.
- Comprobar el umbral de alerta y su persistencia.
- Rechazar o advertir sobre horizontes, matrices y vectores inválidos.
- Verificar que cada escenario conserve una matriz válida.

### 10.4 Prueba integral

Reproducir las cuatro transiciones desde C con matriz base y alternativa. Comprobar resultados e indicadores y comparar al menos dos tramos alternativos con datos sintéticos.

## 11. Entregables

- Código fuente y aplicación funcional.
- Base de datos y/o mecanismo de inicialización.
- Datos sintéticos de demostración identificados como tales.
- Matriz base incorporada y protegida contra modificaciones accidentales.
- Registro y consulta de observaciones.
- Estimación histórica de matriz de transición.
- Proyecciones y visualizaciones.
- Pronóstico por intervalo y alertas por umbral.
- Escenarios guardables y comparables.
- Comparación entre tramos alternativos.
- Análisis estacionario con comprobación matemática y numérica.
- Pruebas automatizadas.
- README con instalación, ejecución, uso, origen de datos y limitaciones.
- Documentación de arquitectura y validación matemática.
- Evidencia de la demostración académica.

## 12. Plan de implementación

1. **Diseño:** leer esta especificación, definir arquitectura, esquema SQLite, interfaces y pruebas. Revisar y aprobar el diseño antes de implementar.
2. **Motor matemático:** estados, clasificación, matrices, validaciones, transiciones, proyecciones y distribución estacionaria; incluir pruebas.
3. **Persistencia:** esquema SQLite y operaciones para tramos, observaciones y escenarios.
4. **Servicios:** filtros, estimación histórica, análisis y escenarios.
5. **Interfaz:** páginas y panel de monitorización.
6. **Integración:** conectar interfaz, servicios, base de datos y motor matemático.
7. **Datos de demostración:** incorporar registros sintéticos y preparar los casos requeridos.
8. **Verificación:** ejecutar pruebas, corregir defectos y verificar resultados manualmente.
9. **Documentación:** completar README, arquitectura, validación matemática y pasos de demostración.

## 13. Instrucciones para el agente de programación

- Leer este archivo antes de realizar cualquier cambio.
- Implementar exclusivamente el alcance del Equipo 09.
- No alterar estados, intervalo de 15 minutos, criterios de clasificación ni matriz base.
- No inventar mediciones reales; identificar claramente los datos sintéticos.
- Respetar la separación entre jornadas y franjas al construir transiciones.
- No conectar registros separados por intervalos faltantes.
- Distinguir cuatro mediciones de cuatro transiciones.
- No afirmar que L, M o C son estados transitorios; el modelo simplemente no define estados absorbentes.
- No afirmar unicidad o convergencia estacionaria sin justificar las condiciones matemáticas.
- Trabajar por etapas y esperar aprobación cuando se solicite revisión del diseño.
- No generar toda la aplicación en una única modificación masiva.
- No reemplazar funcionalidades implementadas sin justificación y aprobación.
- Mantener módulos, responsabilidades y pruebas.
- Ejecutar las pruebas relevantes después de cada etapa.
- Evitar dependencias e infraestructura innecesarias.
- Ante ambigüedades matemáticas o de alcance, documentarlas y solicitar aclaración.
- Al finalizar cada etapa, reportar archivos modificados, funcionalidad completada, pruebas ejecutadas y pendientes.