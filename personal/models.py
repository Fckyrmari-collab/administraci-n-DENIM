from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from finanzas.utils import quincena_de, rango_quincena
from produccion.models import CorteTalla

TIPOS_MAQUINA = [
    ("plana", "Plana"),
    ("dos_agujas", "Dos agujas"),
    ("fileteadora", "Fileteadora"),
    ("cerradora", "Cerradora de codo"),
    ("empretinadora", "Empretinadora"),
    ("presilladora", "Presilladora"),
    ("collarin", "Collarín"),
    ("ojaladora", "Ojaladora"),
    ("botonadora", "Botonadora"),
    ("manual", "Manual (terminación / revisión)"),
    ("otra", "Otra"),
]


class Operario(models.Model):
    nombre = models.CharField(max_length=150)
    documento = models.CharField("cédula", max_length=30, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    fecha_ingreso = models.DateField("fecha de ingreso", null=True, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Maquina(models.Model):
    """Cada máquina del taller y quién la maneja (ej: Collarín 1 → doña Ana)."""

    tipo = models.CharField(max_length=20, choices=TIPOS_MAQUINA)
    codigo = models.CharField(
        "nombre / número", max_length=30, unique=True, help_text="Ej: Plana 12, Collarín 1"
    )
    operario = models.ForeignKey(
        Operario,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maquinas",
        verbose_name="la maneja",
    )
    activa = models.BooleanField(default=True)

    class Meta:
        verbose_name = "máquina"
        verbose_name_plural = "máquinas"
        ordering = ["tipo", "codigo"]

    def __str__(self):
        return self.codigo


class Operacion(models.Model):
    """Una operación que se paga por prenda (ej: cerrar costados, pegar pretina)."""

    nombre = models.CharField(max_length=120, unique=True)
    tipo_maquina = models.CharField("máquina", max_length=20, choices=TIPOS_MAQUINA)
    tarifa = models.PositiveIntegerField("tarifa por prenda ($)")
    activa = models.BooleanField(default=True)

    class Meta:
        verbose_name = "operación"
        verbose_name_plural = "operaciones"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} (${self.tarifa:,})".replace(",", ".")


class RegistroProduccion(models.Model):
    """Lo que hizo un operario: qué corte, qué talla, qué operación y cuántas prendas.
    Con esto se sabe de quién es un pantalón cuando llega un arreglo."""

    fecha = models.DateField(default=timezone.localdate)
    operario = models.ForeignKey(Operario, on_delete=models.PROTECT, related_name="registros")
    corte_talla = models.ForeignKey(
        CorteTalla,
        on_delete=models.PROTECT,
        related_name="registros",
        verbose_name="corte y talla",
    )
    operacion = models.ForeignKey(Operacion, on_delete=models.PROTECT, verbose_name="operación")
    maquina = models.ForeignKey(
        Maquina, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="máquina"
    )
    cantidad = models.PositiveIntegerField("cantidad de prendas")
    tarifa_aplicada = models.PositiveIntegerField(
        "tarifa aplicada ($)",
        blank=True,
        help_text="Se llena sola con la tarifa actual de la operación.",
    )

    class Meta:
        verbose_name = "registro de producción"
        verbose_name_plural = "registros de producción"
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"{self.operario} · {self.corte_talla} · {self.operacion.nombre}"

    def save(self, *args, **kwargs):
        # Guarda la tarifa del momento: si mañana sube, este registro no cambia.
        if self.tarifa_aplicada is None:
            self.tarifa_aplicada = self.operacion.tarifa
        if self.maquina_id is None:
            maquina = self.operario.maquinas.filter(tipo=self.operacion.tipo_maquina).first()
            if maquina:
                self.maquina = maquina
        super().save(*args, **kwargs)

    def valor(self):
        return self.cantidad * (self.tarifa_aplicada or 0)


class Arreglo(models.Model):
    """Pantalones que volvieron para arreglo. Se anota cuántos le llegaron
    a la operaria y cuántos se le descuentan."""

    fecha = models.DateField(default=timezone.localdate)
    corte_talla = models.ForeignKey(
        CorteTalla, on_delete=models.PROTECT, related_name="arreglos", verbose_name="corte y talla"
    )
    operario = models.ForeignKey(
        Operario, on_delete=models.PROTECT, related_name="arreglos", verbose_name="operaria responsable"
    )
    operacion = models.ForeignKey(
        Operacion,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name="operación con el defecto",
    )
    cantidad = models.PositiveIntegerField("arreglos que le llegaron")
    cantidad_descontada = models.PositiveIntegerField("arreglos que se le descuentan", default=0)
    valor_unitario_descuento = models.PositiveIntegerField(
        "valor a descontar por cada uno ($)",
        blank=True,
        help_text="Si se deja vacío, se usa la tarifa de la operación.",
    )
    observaciones = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"Arreglo {self.corte_talla} · {self.operario}"

    def clean(self):
        if self.cantidad_descontada > (self.cantidad or 0):
            raise ValidationError(
                {"cantidad_descontada": "No se pueden descontar más arreglos de los que llegaron."}
            )

    def save(self, *args, **kwargs):
        if self.valor_unitario_descuento is None:
            self.valor_unitario_descuento = self.operacion.tarifa if self.operacion_id else 0
        super().save(*args, **kwargs)

    def descuento(self):
        return self.cantidad_descontada * (self.valor_unitario_descuento or 0)


def _anio_actual():
    return quincena_de(timezone.localdate())[0]


def _mes_actual():
    return quincena_de(timezone.localdate())[1]


def _quincena_actual():
    return quincena_de(timezone.localdate())[2]


class PagoOperario(models.Model):
    """Anticipos y pagos de quincena a un operario."""

    TIPOS = [("anticipo", "Anticipo / vale"), ("pago", "Pago de quincena")]
    QUINCENAS = [(1, "1ª quincena (1 al 15)"), (2, "2ª quincena (16 a fin de mes)")]
    MESES = [(i, n) for i, n in enumerate(
        ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"], start=1)]

    operario = models.ForeignKey(Operario, on_delete=models.PROTECT, related_name="pagos")
    fecha = models.DateField("fecha del pago", default=timezone.localdate)
    tipo = models.CharField(max_length=10, choices=TIPOS, default="pago")
    monto = models.PositiveBigIntegerField("monto ($)")
    anio = models.PositiveIntegerField("año de la quincena", default=_anio_actual)
    mes = models.PositiveSmallIntegerField("mes de la quincena", choices=MESES, default=_mes_actual)
    quincena = models.PositiveSmallIntegerField(choices=QUINCENAS, default=_quincena_actual)
    nota = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "pago / anticipo a operario"
        verbose_name_plural = "pagos y anticipos a operarios"
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.operario} · {self.fecha:%d/%m/%Y}"


def liquidar(operario, anio, mes, quincena):
    """Calcula lo que se le debe a un operario en una quincena."""
    inicio, fin = rango_quincena(anio, mes, quincena)
    registros = operario.registros.filter(fecha__range=(inicio, fin)).select_related(
        "corte_talla__corte__referencia", "operacion"
    )
    arreglos = operario.arreglos.filter(fecha__range=(inicio, fin))
    pagos = operario.pagos.filter(anio=anio, mes=mes, quincena=quincena)

    producido = sum(r.valor() for r in registros)
    prendas = sum(r.cantidad for r in registros)
    descuentos = sum(a.descuento() for a in arreglos)
    anticipos = pagos.filter(tipo="anticipo").aggregate(t=Sum("monto"))["t"] or 0
    pagado = pagos.filter(tipo="pago").aggregate(t=Sum("monto"))["t"] or 0
    neto = producido - descuentos - anticipos
    return {
        "operario": operario,
        "inicio": inicio,
        "fin": fin,
        "registros": registros,
        "arreglos": arreglos,
        "pagos": pagos,
        "prendas": prendas,
        "producido": producido,
        "descuentos": descuentos,
        "anticipos": anticipos,
        "neto": neto,
        "pagado": pagado,
        "saldo": neto - pagado,
    }
