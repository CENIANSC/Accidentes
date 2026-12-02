from src.notas_laboratorio import (
    siguiente_pulsacion, mensaje_configuracion, SUMATORIA, DEPARTAMENTO,
    SEMILLA_42, LAMBDA_CERO,
)


def test_pulsaciones_y_desbloqueo():
    contador = 0
    for i in range(1, 12):
        contador, mensaje, abierto = siguiente_pulsacion(contador)
        assert contador == min(i, 10)
        assert abierto == (i >= 10)
        assert mensaje == {5: SUMATORIA, 10: DEPARTAMENTO}.get(i)


def test_activaciones_configuracion():
    assert mensaje_configuracion('semilla', 42) == SEMILLA_42
    assert mensaje_configuracion('semilla', 41) is None
    assert mensaje_configuracion('lambda', 0.0) == LAMBDA_CERO
    assert mensaje_configuracion('lambda', 0.5) is None
    assert mensaje_configuracion('otro', 42) is None
