from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from finanzas.models import Proveedor


class Marca(models.Model):
    """La marca (cliente) dueña del pantalón, que le paga al taller por cada corte."""

    nombre = models.CharField(max_length=150, unique=True)
    nit = models.CharField("NIT / cédula", max_length=30, blank=True)
    contacto = models.CharField(max_length=150, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre

    def saldo_por_cobrar(self):
        return sum(c.saldo_por_cobrar() for c in self.cortes_qs())

    def cortes_qs(self):
        return Corte.objects.filter(referencia__marca=self)


class Referencia(models.Model):
    """Modelo de pantalón de una marca (ya viene con su molde)."""

    marca = models.ForeignKey(Marca, on_delete=models.PROTECT, related_name="referencias")
    codigo = models.CharField("código", max_length=50)
    descripcion = models.CharField("descripción", max_length=200, blank=True)

    class Meta:
        ordering = ["marca__nombre", "codigo"]
        constraints = [
            models.UniqueConstraint(fields=["marca", "codigo"], name="referencia_unica_por_marca")
        ]

    def __str__(self):
        return f"Ref {self.codigo} · {self.marca.nombre}"


class Corte(models.Model):
    """Un corte (lote) de pantalones de una referencia. Ej: corte 324 de 600 unidades."""

    ESTADOS = [
        ("corte", "En corte"),
        ("confeccion", "En confección"),
        ("tintoreria", "En tintorería"),
        ("terminacion", "En terminación"),
        ("entregado", "Entregado a la marca"),
    ]

    numero = models.CharField("No. de corte", max_length=30, unique=True)
    referencia = models.ForeignKey(Referencia, on_delete=models.PROTECT, related_name="cortes")
    fecha = models.DateField("fecha de llegada / corte", default=timezone.localdate)
    estado = models.CharField(max_length=20, choices=ESTADOS, default="corte")
    precio_unitario = models.PositiveIntegerField(
        "precio por pantalón ($)",
        default=0,
        help_text="Lo que la marca le paga al taller por cada pantalón.",
    )
    valor_faltante = models.PositiveIntegerField(
        "cobro por pantalón faltante ($)",
        default=0,
        help_text="Lo que la marca le cobra al taller por cada pantalón que falte.",
    )
    observaciones = models.TextField(blank=True)

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"Corte {self.numero} ({self.referencia.codigo})"

    @property
    def marca(self):
        return self.referencia.marca

    # --- Cantidades ---
    def cantidad_total(self):
        return self.tallas.aggregate(t=Sum("cantidad"))["t"] or 0

    def cantidad_entregada(self):
        return self.entregas.aggregate(t=Sum("cantidad"))["t"] or 0

    def pendientes_por_entregar(self):
        return max(self.cantidad_total() - self.cantidad_entregada(), 0)

    def faltantes(self):
        """Solo cuentan como faltantes cuando el corte ya se marcó como entregado."""
        if self.estado != "entregado":
            return 0
        return self.pendientes_por_entregar()

    def faltantes_tintoreria(self):
        return sum(e.faltantes() or 0 for e in self.envios_tintoreria.all())

    # --- Dinero con la marca ---
    def valor_a_cobrar(self):
        return self.cantidad_entregada() * self.precio_unitario

    def descuento_faltantes(self):
        return self.faltantes() * self.valor_faltante

    def total_pagado_marca(self):
        return self.pagos_marca.aggregate(t=Sum("monto"))["t"] or 0

    def saldo_por_cobrar(self):
        return self.valor_a_cobrar() - self.descuento_faltantes() - self.total_pagado_marca()

    # --- Costos ---
    def costo_mano_de_obra(self):
        return sum(r.valor() for r in self._registros())

    def _registros(self):
        from personal.models import RegistroProduccion

        return RegistroProduccion.objects.filter(corte_talla__corte=self)


class CorteTalla(models.Model):
    """Cuántos pantalones de cada talla trae el corte."""

    corte = models.ForeignKey(Corte, on_delete=models.CASCADE, related_name="tallas")
    talla = models.CharField(max_length=10, help_text="Ej: 28, 30, 32, 34")
    cantidad = models.PositiveIntegerField()

    class Meta:
        verbose_name = "talla del corte"
        verbose_name_plural = "tallas del corte"
        ordering = ["corte", "talla"]
        constraints = [
            models.UniqueConstraint(fields=["corte", "talla"], name="talla_unica_por_corte")
        ]

    def __str__(self):
        return f"Corte {self.corte.numero} · Ref {self.corte.referencia.codigo} · Talla {self.talla}"


class EnvioTintoreria(models.Model):
    """Envío de un corte a la tintorería (externa) y lo que devuelve."""

    corte = models.ForeignKey(Corte, on_delete=models.PROTECT, related_name="envios_tintoreria")
    tintoreria = models.ForeignKey(
        Proveedor,
        on_delete=models.PROTECT,
        related_name="envios_tintoreria",
        limit_choices_to={"tipo": Proveedor.TIPO_TINTORERIA},
        verbose_name="tintorería",
    )
    fecha_envio = models.DateField("fecha de envío", default=timezone.localdate)
    cantidad_enviada = models.PositiveIntegerField("cantidad enviada")
    fecha_devolucion = models.DateField("fecha en que devolvió", null=True, blank=True)
    cantidad_devuelta = models.PositiveIntegerField(
        "cantidad entregada por la tintorería",
        null=True,
        blank=True,
        help_text="Déjelo vacío mientras el corte siga en la tintorería.",
    )
    valor_cobrado = models.PositiveBigIntegerField(
        "valor que cobra la tintorería ($)", default=0
    )
    observaciones = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "envío a tintorería"
        verbose_name_plural = "envíos a tintorería"
        ordering = ["-fecha_envio", "-id"]

    def __str__(self):
        return f"Corte {self.corte.numero} → {self.tintoreria.nombre}"

    def faltantes(self):
        if self.cantidad_devuelta is None:
            return None
        return max(self.cantidad_enviada - self.cantidad_devuelta, 0)

    def estado(self):
        f = self.faltantes()
        if f is None:
            return "En tintorería"
        if f == 0:
            return "Completo"
        return f"Con faltantes ({f})"

    def clean(self):
        if self.cantidad_devuelta is not None and self.cantidad_devuelta > self.cantidad_enviada:
            raise ValidationError(
                {"cantidad_devuelta": "No puede devolver más de lo que se envió."}
            )


class EntregaMarca(models.Model):
    """Pantalones terminados que se le entregan a la marca."""

    corte = models.ForeignKey(Corte, on_delete=models.PROTECT, related_name="entregas")
    fecha = models.DateField(default=timezone.localdate)
    cantidad = models.PositiveIntegerField()
    remision = models.CharField("No. remisión", max_length=50, blank=True)

    class Meta:
        verbose_name = "entrega a la marca"
        verbose_name_plural = "entregas a la marca"
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"Entrega {self.cantidad} u. · Corte {self.corte.numero}"


class PagoMarca(models.Model):
    """Lo que la marca le paga al taller por un corte."""

    corte = models.ForeignKey(Corte, on_delete=models.PROTECT, related_name="pagos_marca")
    fecha = models.DateField(default=timezone.localdate)
    monto = models.PositiveBigIntegerField("monto ($)")
    nota = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "pago recibido de la marca"
        verbose_name_plural = "pagos recibidos de las marcas"
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"Pago {self.fecha:%d/%m/%Y} · Corte {self.corte.numero}"
