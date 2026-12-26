"""Reglas para aceptar, marcar y reconstruir lecturas (decisiones D4 a D6)."""

from statistics import median


def imposible(volumen, capacidad_maxima):
    """D5: el motivo por el que un volumen no puede ser cierto, o None."""
    if volumen < 0:
        return "volumen negativo"
    if volumen > capacidad_maxima * 1.05:
        return "supera en más de 5% la capacidad máxima"
    return None


def dudosas(volumenes, capacidad):
    """D6: posiciones con un salto de más de 20 puntos que se regresa o que aún no se confirma."""
    salto = 0.2 * capacidad
    marcadas = []
    for i in range(1, len(volumenes)):
        subida = volumenes[i] - volumenes[i - 1]
        if abs(subida) <= salto:
            continue
        if i + 1 == len(volumenes):
            marcadas.append(i)
        else:
            vuelta = volumenes[i + 1] - volumenes[i]
            if abs(vuelta) > salto and vuelta * subida < 0:
                marcadas.append(i)
    return marcadas


def volumen_sinagua(volumen, porcentaje, capacidad):
    """D4: centro de lo que cumplen a la vez el volumen y el porcentaje redondeados, o None."""
    bajo = max(volumen - 0.05, (porcentaje - 0.05) * capacidad / 100)
    alto = min(volumen + 0.05, (porcentaje + 0.05) * capacidad / 100)
    return (bajo + alto) / 2 if bajo <= alto else None


def coincide(nuevas, conocidas, capacidad):
    """Si en las fechas comunes la diferencia mediana es menor a 0.5% de la capacidad."""
    diferencias = [abs(v - conocidas[f]) for f, v in nuevas.items() if f in conocidas]
    return bool(diferencias) and median(diferencias) < 0.005 * capacidad
