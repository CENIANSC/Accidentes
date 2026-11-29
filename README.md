# Laboratorio Nacional de Siniestralidad Vial · V11.0

Plataforma Streamlit para análisis estadístico y geoespacial en las 32 entidades federativas de México.

## Actualizar desde GitHub Desktop

1. Descomprime el ZIP en una carpeta temporal. En GitHub Desktop abre tu repositorio existente y usa **Repository → Show in Explorer**.
2. Copia el **contenido** de la carpeta `Accidentes-main` del ZIP (incluyendo `.streamlit`, `.github` y archivos ocultos) a la raíz de tu repositorio. Reemplaza los archivos existentes cuando Windows lo solicite; no borres la carpeta `.git` ni tus bases municipales adicionales.
3. En GitHub Desktop revisa Changes, escribe `V11 - KDE cartográfica y comparación municipal`, pulsa **Commit to main** (o tu rama de publicación) y **Push origin**.
4. En Streamlit Community Cloud conserva `app.py` como punto de entrada. El cambio de `requirements.txt` instala las dependencias. Si es necesario, reinicia la app desde Manage app. Se recomienda Python 3.11 o 3.12.
5. Primero prueba Guanajuato → Irapuato. Después selecciona otra entidad y municipio: debe aparecer su límite cuando INEGI esté disponible, sin reutilizar la base de Irapuato. Carga una base de ese territorio o ATUS.

### Prueba local (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

### Fuentes de datos y cobertura

- `data/accidentes.xlsx`: archivo original de Irapuato, 8,140 filas, conservado sin cambios. No representa otros municipios. Para el artículo 2020–2025 selecciona ese periodo explícitamente; en V8 todas las estadísticas usaban coordenadas dentro del límite. Para replicarlo, elige **Solo coordenadas dentro del municipio (compatible V8)** y desactiva homologaciones nuevas si procede. El mapa y los indicadores ahora se sincronizan con la zona activa.
- `data/municipios/CVEGEO.xlsx`: almacenamiento opcional de bases municipales, clave de cinco dígitos; prevalece sobre la base predeterminada de Irapuato. No se guardan automáticamente las cargas web.
- **ATUS**: descarga los CSV oficiales o ZIP anuales de [INEGI ATUS](https://www.inegi.org.mx/programas/accidentes/) / [descarga masiva](https://www.inegi.org.mx/app/descarga/ficha.html?ag=0&f=csv&tit=81640), elige la fuente ATUS e impórtalos. Se reconocen ID_ENTIDAD/ID_MUNICIPIO y CVE_ENT/CVE_MUN (también EDO/MPIO). Se filtra por clave; el resumen por municipio/año permite comparar. No incluye automáticamente todos los microdatos nacionales ni los geocodifica. Los archivos tabulares normalmente no incluyen coordenadas individuales; sin ellas se habilitan estadísticas, no mapas de puntos. INEGI publica coordenadas para municipios seleccionados desde 2019. Revisa diccionarios de cada año, especialmente certificados cero, códigos de no especificado y unidades. Los archivos grandes deben dividirse por año (carga máxima 200 MB; ZIP descomprimido máximo 600 MB). No combines archivos que se superponen en años o cobertura.
- **VMRC/población**: importa una tabla anual CSV/XLSX con `CVEGEO,ANIO,VEHICULOS,POBLACION,FUENTE`. Una fila por municipio y año; faltantes no se imputan. Se entrega `data/denominadores_ejemplo.csv` con la cifra de 2025 de Irapuato proporcionada por el autor, pendiente de cotejo. La tasa usa los registros anuales antes de filtros y no acredita un año completo. No usar el ejemplo para otros años. Fuente: [VMRC](https://www.inegi.org.mx/programas/vehiculosmotor/).
- **Comparación territorial**: importa ATUS o un resumen independiente con `CVEGEO,ANIO,Accidentes` (una fila por clave/año). No mezcla fuentes ni reemplaza faltantes por cero. El archivo admite NOM_MUN y FUENTE opcionales. Los nombres se resuelven mediante el catálogo oficial o, si no está disponible, mediante las claves. Los denominadores del módulo anual se reutilizan para todos los municipios; se generan frecuencias, tasas, cambios, ranking, mapa y referencias de la base cargada.

### Catálogo y límites

[Servicio oficial INEGI](https://www.inegi.org.mx/servicios/catalogounico/): `https://gaia.inegi.org.mx/wscatgeo/v2/mgem/{cve_ent}` (catálogo) y `.../geo/mgem/{cvegeo}` (geometría). Selección dinámica de entidad y municipio. La validación reconoce polígonos en México, no solo Guanajuato, y contrasta la clave cuando está presente. Sin límite, la app muestra datos tabulares con advertencia; no crea mapas con límites inventados.

Se puede guardar un respaldo desde una computadora con internet:

```powershell
.venv\Scripts\python scripts\actualizar_territorio.py --todos --municipio 11017 --municipio 14039
```

Los JSON oficiales van en `data/catalogos/11.json` (por estado); las geometrías GeoJSON WGS84 con propiedad `cvegeo` en `data/limites/11017.geojson`. También se pueden cargar respaldos desde la interfaz cuando el servicio falla. Solo se incluye el catálogo de Guanajuato como respaldo inicial heredado del repositorio; el resto se solicita al servicio. No se distribuyen límites sin verificar. Para uso offline debes obtener los respaldos antes de perder conectividad. El fondo OpenStreetMap requiere acceso a internet.

## Estructura de datos municipales

Una fila por accidente. Excel `.xlsx` o CSV con encabezados: FECHA, HORA, COLONIA, CALLE1, CALLE2, LATITUD, LONGITUD, VEHÍCULOS PARTICIPANTES, TIPO DE ACCIDENTE, CAUSA. Columnas sin información: N/E o vacías. La plantilla básica se conserva. La avanzada añade folio anónimo, clave, severidad, víctimas, iluminación, clima, superficie, velocidad, configuración y dispositivos de protección. La interfaz calcula severidad/víctimas si existen; otros campos avanzados quedan disponibles en la plantilla para estudios futuros. No subir datos personales. Fechas ISO AAAA-MM-DD o fecha Excel; horas de 24 horas. Madrugada 00–05, mañana 06–11, tarde 12–17, noche 18–23.

## Métodos y reproducibilidad

- Auditoría: fechas inválidas, coordenadas faltantes/no numéricas, inválidas (rango mundial y 0,0), fuera y dentro, límite no disponible; candidatos a duplicado exacto sin eliminación automática. La categoría original se conserva. Las equivalencias conservadoras se pueden apagar o ampliar por CSV (`CAMPO,ORIGINAL,HOMOLOGADO`).
- Universo estadístico municipal: fechas válidas, excluye puntos fuera del límite, conserva registros sin ubicación verificable bajo pertenencia municipal declarada. Universo V8: solo dentro del polígono. Sin límite no hay verificación. Pertenencia de un punto no demuestra precisión de geocodificación. En una zona dibujada solo entran puntos ubicables.
- Calor visual y agrupaciones: todos los puntos elegibles. Capa individual: todos hasta 20,000; por encima se desactiva, no se muestra una muestra como si fuera la población completa. Los conteos no son tasas de riesgo.
- Matriz hora × día (CSV, HTML, JPG 300 dpi); estadísticas descriptivas e intersecciones por pares de nombres; los faltantes de cobertura temporal no equivalen a cero.
- KDE aproximada por malla regular y convolución gaussiana, proyección azimutal equidistante local; ancho de banda y tamaño de celda en metros; densidad en eventos/km², sin corrección de bordes ni exposición. Superficie ráster con recorte aproximado por centro de píxel, escala cuantitativa, máximo y coordenadas del centro de celda, puntos opcionales, comparación de años y sensibilidad con escala común. Máximo de 350,000 celdas de envolvente. Exportaciones JPG 300 dpi, SVG, CSV y GeoJSON si hay hasta 20,000 celdas; sin teselas externas para las figuras estáticas.
- DBSCAN: coordenadas métricas, epsilon y mínimo de muestras configurables; límite 30,000 eventos. Ruido = -1. Es agrupamiento exploratorio.
- Moran global y local, Getis-Ord Gi*: cuadrícula métrica que incluye celdas de conteo cero dentro/intersectantes del territorio elegido, vecinos reina; Moran estandarizado por fila, Gi* pesos binarios con foco incluido. Prueba de permutación global bilateral con semilla fija 42; p=(extremos+1)/(permutaciones+1); BH para comparaciones múltiples locales. No es la prueba condicional local de PySAL; no confundir con sus p-valores. Las celdas de borde pueden tener áreas distintas. Máximo 4,000 celdas de envolvente. Aumenta el tamaño de celda si se supera el límite. Resultados sensibles a resolución, escala, cobertura y distribución de la red vial. No implican causalidad o riesgo ajustado por exposición. Los módulos necesitan validación metodológica para publicación.
- Exportación: manifiesto JSON con SHA-256 de fuente, geometría, filtros, auditoría, equivalencias y parámetros ejecutados; Excel de tablas agregadas; GeoJSON de límite y mallas; CSV de agrupamientos y estadísticos. Los registros excluidos tienen descarga de auditoría. La base original no se modifica.

## Verificación y limitaciones de esta entrega

Se ejecutaron pruebas unitarias con Python sobre la base original, catálogos y geometrías sintéticos, importación ATUS de prueba, clasificación y métodos espaciales. No se pudo ejecutar Streamlit ni consultar INEGI desde el entorno de construcción: no había paquetes Streamlit/streamlit-folium ni conectividad de red. El servicio se usa conforme a documentación oficial; se necesita probar la integración real en tu despliegue. Las geometrías sintéticas de pruebas no son límites oficiales ni se usan en producción. No se incluyeron descargas nacionales masivas, conexión directa a API VMRC, pronósticos, segmentos viales ni evaluación causal de intervenciones. No se instalaron DuckDB ni Parquet; los CSV ATUS se procesan por bloques con Pandas. No se cambió el repositorio remoto.

Pruebas: `python -m pip install pytest` y `python -m pytest -q`. El workflow de GitHub incluido comprueba el código al hacer push (si Actions está habilitado).

## Novedades V11: guía de uso

### KDE
- Selecciona los filtros del explorador (fechas, municipio o zona, tipos, etc.). En Laboratorio científico → Densidad y agrupamientos elige una escala orientativa o personalizada. Inicio recomendado para cabecera/colonias: celda 100 m, ancho 500 m; son parámetros exploratorios, no óptimos validados. Una celda de 50 m puede superar el límite de cálculo para municipios extensos: delimita la zona o usa una celda mayor. El ancho es la desviación estándar gaussiana y debe ser al menos la celda.
- Elige periodo filtrado, dos años o sensibilidad con tres anchos. Pulsa Calcular KDE. En la comparación, la malla y escala de color son comunes; no se anualizan periodos incompletos ni se ajusta por exposición. El valor máximo corresponde al centro de una celda, no al lugar exacto de un accidente. El mapa en línea usa una reproyección ráster con recorte por centro de píxel. La escala cartográfica aparece abajo a la izquierda.
- Activa la superposición de accidentes originales cuando sea útil. Exporta JPG 300 dpi, SVG y CSV, junto con los parámetros, la geometría y las celdas vectoriales si no exceden 20,000. Las figuras estáticas incluyen límite, coordenadas métricas, escala, norte de cuadrícula y leyenda. No incluyen el fondo OpenStreetMap.

### Comparación municipal
- Carga resumen anual (`CVEGEO,ANIO,ACCIDENTES,NOM_MUN,FUENTE`) o microdatos ATUS. No es necesario cargar una base de accidentes individual para usar el resumen. Una fila por municipio-año; cero explícito significa cero reportado, vacío o ausencia significa no disponible. FUENTE debe representar un sistema homogéneo; la app no certifica que los criterios sean comparables. El nombre es opcional.
- Carga una sola tabla de denominadores de todos los municipios deseados (`CVEGEO,ANIO,VEHICULOS,POBLACION,FUENTE`) en Parque vehicular y/o población anual. Las tasas se unen por clave/año; no se imputan datos ni se dividen por denominadores no positivos. Los conteos municipales individuales se basan en fechas válidas y excluyen puntos fuera; ATUS usa la clave declarada.
- Selecciona estados, hasta 12 municipios, indicador y periodo. La variación anual usa años consecutivos, la del periodo usa sus extremos. Si falta un dato o el inicial es cero, el porcentaje no es calculable. El ranking puede ampliarse a todos los municipios con fila del año en las entidades elegidas. El coroplético cubre los municipios seleccionados; gris es dato ausente y los límites no disponibles se reportan.
- Referencias estatales/nacional: para conteos, promedio aritmético de municipios con dato; para tasas, total de eventos dividido entre suma de denominadores de los mismos pares válidos. Se informa el número de municipios válidos frente a las filas disponibles. No son cifras oficiales de todo el estado o país cuando la fuente está incompleta.
- Se corrigió el conflicto entre la tabla de intersecciones y el resumen ATUS. Exportaciones CSV separadas y parámetros en el manifiesto de análisis cuando existe una base individual.

### Pruebas V11 y limitaciones
Se ejecutan las seis pruebas de V10 y pruebas nuevas de tasas, ceros, faltantes, variaciones, ponderación, fuentes, malla, reproyección ráster y exportación de mapas. La aplicación completa requiere validación de integración en Streamlit y del servicio INEGI en el despliegue. Se mantiene sin créditos visibles de autoría. El historial del repositorio, URL de alojamiento y metadatos de las bases pueden revelar identidad; anonimizar estos elementos por separado antes de compartir con evaluadores.
