import calendar
from datetime import date


def pesos(valor):
    """Formatea un número como pesos colombianos: 1234567 -> '$ 1.234.567'."""
    valor = int(valor or 0)
    signo = "-" if valor < 0 else ""
    return f"{signo}$ {abs(valor):,}".replace(",", ".")


def rango_quincena(anio, mes, quincena):
    """Devuelve (fecha_inicio, fecha_fin) de una quincena.
    quincena 1 = del 1 al 15, quincena 2 = del 16 al último día del mes."""
    if quincena == 1:
        return date(anio, mes, 1), date(anio, mes, 15)
    ultimo = calendar.monthrange(anio, mes)[1]
    return date(anio, mes, 16), date(anio, mes, ultimo)


def quincena_de(fecha):
    """Devuelve (anio, mes, quincena) para una fecha."""
    return fecha.year, fecha.month, 1 if fecha.day <= 15 else 2
