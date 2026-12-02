# Riesgos Urbanos + CVRP v1.4.1 — Red vial real de OpenStreetMap

La versión 1.4.1 mantiene el **Modo A** del artículo (Haversine y penalización multiplicativa sobre círculos construidos a partir de empalmes). En **Modo B** incorpora tres fuentes de vialidad:

1. **Descargar calles REALES de OpenStreetMap (OSMnx).** Selecciona centro (latitud, longitud) y radio de estudio, y presiona el botón de descarga. Requiere acceso de Streamlit Cloud al servicio Overpass. Descarga los arcos transitables por vehículos (`network_type="drive"`) y los exporta como GeoJSON dirigido EPSG:4326. Puedes descargar ese GeoJSON para conservar la misma red en futuras ejecuciones o usarlo en QGIS.
2. **Subir tu propia red vial GeoJSON desde QGIS.** Se mantiene el flujo previo.
3. **Red ARTIFICIAL:** exclusivamente para pruebas.

## Despliegue en GitHub y Streamlit

Sube el **contenido completo** de este ZIP a la raíz del repositorio, reemplazando `app.py`, `src/` y `requirements.txt`. **No combines versiones.** Inicia con `app.py` como archivo principal. La cabecera muestra el título académico, el autor, el programa doctoral y UPAEP; los números de versión solo se conservan internamente para comprobar compatibilidad.

`requirements.txt` incorpora `osmnx>=2.1,<3` y `pycountry` para el catálogo de países. Requiere Python 3.11+ (`.python-version` fija 3.11). Streamlit Community Cloud instalará dependencias al desplegar.

## Uso con calles reales

1. Carga tu Excel de riesgos y realiza K-Means + análisis de empalmes.
2. Abre **CVRP experimental**, carga un Excel de clientes con demandas y define depósito, capacidad y vehículos.
3. Selecciona **Modo B — Extensión vial** y **Descargar calles REALES de OpenStreetMap**.
4. Configura el centro y radio de descarga (comienza con 2,500 metros). Descarga la red con el botón.
5. Guarda el archivo `riskzones_osm_drive_2500m.geojson` ofrecido en pantalla para experimentos reproducibles.
6. Ejecuta los escenarios con λ = 0 y λ > 0. Compara distancia, exposición, costos y rutas sobre calles.

**IMPORTANTE:** el área descargada debe cubrir **todos** los clientes y el depósito, incluidos caminos intermedios. Si las visitas quedan fuera del radio o aparecen a más de 250 m del vértice vial más cercano, amplía el área, ajusta el umbral justificadamente o revisa los puntos. Descargas mayores pueden superar 12,000 vértices o 22 MB y serán rechazadas para evitar saturar el servicio gratuito; en ese caso divide el estudio en áreas o usa una instancia reducida.

Los datos de OpenStreetMap **no garantizan cobertura, accesos, sentidos de circulación, restricciones de giro o tráfico actualizado**, y el motor conecta los clientes al vértice de red más próximo mediante un tramo geométrico. No representa restricciones de giro ni demanda por horario. La conexión a Overpass puede fallar o demorarse por cuotas y restricciones del servidor. La red guardada permite reproducir experimentos sin volver a consultar Overpass. Los resultados deben validarse antes de emplearse en distribución real.

## Precisión metodológica

- Modo A: costo multiplicativo por arco secante (artículo), líneas Haversine no transitables.
- Modo B: costo por **distancia vial más λ multiplicado por la longitud vial dentro de la unión de círculos**. OSMnx es solo el origen de los arcos de calle, no un solucionador CVRP.
- Se mantienen tres heurísticas: búsqueda local, tabú y colonia de hormigas (ACO); ninguna garantiza óptimo global.
- La red vial real se descarga **en tiempo de uso**. El proyecto no incluye un extracto OSM de Irapuato precargado, dado que no se ha podido obtener y validar una descarga real en este entorno.

## Validación

Ejecuta `python -m pytest -q`. Las pruebas de la conversión de un grafo de OSMnx a GeoJSON y de univocidad vial se realizan **sin Internet**, con un grafo simulado. Una verificación integral de descarga en Streamlit Cloud y de exactitud de los datos OSM debe hacerse en el despliegue real.

## Personalización de la interfaz

- Encabezado: **Riesgos urbanos|K-Means y CVRP**, **Daniel A. Aguirre Ibarra**, **Doctorado en Logística y Dirección de la Cadena de Suministro**, **UPAEP**.
- Área de estudio configurable por radio urbano (1–40 km) o límite poligonal GeoJSON WGS84 proporcionado por el usuario. No se ofrece la opción sin filtro.
- Los empalmes se construyen **exclusivamente con envolventes convexas**. No se ofrece la alternativa de círculos K-Means para formar empalmes.
- El Modo B utiliza los círculos finales de los empalmes como áreas de penalización; tampoco ofrece círculos individuales de K-Means.
- La pantalla principal no presenta subtítulos de versiones o paquetes y se eliminó el texto inmediatamente inferior a la descarga de resultados QGIS y manifiesto.

## Configuración geográfica internacional (v1.4.0)

- Carga los registros propios; el centro inicial se calcula con la mediana geográfica de los puntos. El radio sugerido se ajusta a la extensión de los registros hasta 40 km.
- Alternativamente, selecciona **Buscar ciudad** y el país, escribe el nombre de la localidad, pulsa Buscar y filtra las coincidencias por región. Se emplea GeoNames vía Open-Meteo (Internet; servicio gratuito para uso no comercial). No se envían registros de incidentes. Si no hay conexión, usa coordenadas manuales o el centro de los registros.
- La búsqueda no devuelve límites oficiales. Para filtrado municipal, carga un GeoJSON poligonal WGS84 de tu fuente de preferencia.
- El depósito del CVRP toma como valor inicial el centro de estudio y la descarga OSM parte del depósito; ambos se pueden ajustar. Carga tus propios clientes. La red artificial y los ejemplos suministrados corresponden a Irapuato, con datos simulados.
- El área de análisis es urbana local, compatible con UTM (80° S a 84° N); no es un modelo de enrutamiento entre países. La red OSM tiene un radio de descarga independiente, de 500 a 5,000 m.
- El manifiesto incluye la configuración geográfica y la huella del límite cuando se proporciona. Los archivos descargados utilizan el prefijo `riskzones_`.
- Las notas del laboratorio en Metodología contienen una pequeña sorpresa de interfaz; no interviene en los cálculos ni exportaciones.

## Versión 1.4.1

Interfaz depurada: explicaciones técnicas concentradas en Metodología y ayudas desplegables, con advertencias y formatos de entrada conservados. Las pequeñas sorpresas de interfaz se gestionan por sesión; no alteran datos, semillas, matrices, resultados ni manifiestos. Los cambios de semilla y λ conservan su efecto científico normal.
