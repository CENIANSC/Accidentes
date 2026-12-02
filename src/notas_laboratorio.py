"""Mensajes lúdicos: funciones puras, sin dependencias del modelo científico."""

CAFE = 'La ruta óptima existe. Encontrarla antes de que se enfríe el café es otro problema.'
SUMATORIA = 'Has encontrado una solución que no estaba en el espacio de búsqueda.'
DEPARTAMENTO = 'Departamento de soluciones óptimas para problemas imposibles'
DEPARTAMENTO_NOTA = 'Horario de atención: hasta que converja el algoritmo.'
SEMILLA_42 = 'La respuesta al universo. El CVRP sigue pendiente.'
LAMBDA_CERO = 'El optimismo también es una estrategia, aunque no siempre óptima.'


def siguiente_pulsacion(total: int) -> tuple[int, str | None, bool]:
    """Desbloquea una sorpresa a las cinco pulsaciones y otra a las diez."""
    nuevo = min(10, max(0, int(total)) + 1)
    mensaje = SUMATORIA if nuevo == 5 else DEPARTAMENTO if total < 10 and nuevo == 10 else None
    return nuevo, mensaje, nuevo >= 10


def mensaje_configuracion(campo: str, valor: float) -> str | None:
    """Solo devuelve texto; no modifica parámetros, semilla ni generador aleatorio."""
    if campo == 'semilla' and valor == 42:
        return SEMILLA_42
    if campo == 'lambda' and valor == 0:
        return LAMBDA_CERO
    return None
