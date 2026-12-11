from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class Proveedor(models.Model):
    """Proveedores de tela, insumos y tintorerías (servicio externo)."""

    TIPO_TELA = "tela"
    TIPO_INSUMOS = "insumos"
    TIPO_TINTORERIA = "tintoreria"
    TIPO_OTRO = "otro"
    TIPOS = [
        (TIPO_TELA, "Tela"),
        (TIPO_INSUMOS, "Insumos (hilos, botones, cremalleras...)"),
        (TIPO_TINTORERIA, "Tintorería"),
        (TIPO_OTRO, "Otro"),
    ]

    nombre = models.CharField(max_length=150)
    nit = models.CharField("NIT / cédula", max_length=30, blank=True)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "proveedor"
        verbose_name_plural = "proveedores"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"

    # --- Cuentas ---
    def total_compras(self):
        return self.compras.aggregate(t=Sum("valor_total"))["t"] or 0

    def total_servicios_tintoreria(self):
        # Lo que cobra una tintorería por los envíos de cortes
        return self.envios_tintoreria.aggregate(t=Sum("valor_cobrado"))["t"] or 0

    def total_deuda(self):
        return self.total_compras() + self.total_servicios_tintoreria()

    def total_pagado(self):
        return self.pagos.aggregate(t=Sum("monto"))["t"] or 0

    def saldo_pendiente(self):
        return self.total_deuda() - self.total_pagado()


class Compra(models.Model):
    """Una compra a un proveedor (tela, insumos, etc.)."""

    UNIDADES = [
        ("metros", "Metros"),
        ("unidades", "Unidades"),
        ("rollos", "Rollos"),
        ("kg", "Kilogramos"),
        ("conos", "Conos"),
        ("otro", "Otro"),
    ]

    proveedor = models.ForeignKey(Proveedor, on_delete=models.PROTECT, related_name="compras")
    fecha = models.DateField(default=timezone.localdate)
    descripcion = models.CharField("descripción", max_length=200, help_text="Ej: Tela índigo 12 oz")
    cantidad = models.DecimalField(max_digits=12, decimal_places=2)
    unidad = models.CharField(max_length=20, choices=UNIDADES, default="metros")
    valor_total = models.PositiveBigIntegerField("valor total ($)")
    factura = models.CharField("No. factura / remisión", max_length=50, blank=True)

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"{self.fecha:%d/%m/%Y} · {self.descripcion} · {self.proveedor.nombre}"

    def total_pagado(self):
        return self.pagos.aggregate(t=Sum("monto"))["t"] or 0

    def saldo(self):
        return self.valor_total - self.total_pagado()


class PagoProveedor(models.Model):
    """Cada pago o abono que la empresa le hace a un proveedor."""

    METODOS = [
        ("efectivo", "Efectivo"),
        ("transferencia", "Transferencia"),
        ("cheque", "Cheque"),
        ("otro", "Otro"),
    ]

    proveedor = models.ForeignKey(Proveedor, on_delete=models.PROTECT, related_name="pagos")
    compra = models.ForeignKey(
        Compra,
        on_delete=models.PROTECT,
        related_name="pagos",
        null=True,
        blank=True,
        help_text="Opcional: la compra que se está pagando.",
    )
    fecha = models.DateField(default=timezone.localdate)
    monto = models.PositiveBigIntegerField("monto ($)")
    metodo = models.CharField("método", max_length=20, choices=METODOS, default="transferencia")
    nota = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "pago a proveedor"
        verbose_name_plural = "pagos a proveedores"
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"Pago {self.fecha:%d/%m/%Y} a {self.proveedor.nombre}"

    def clean(self):
        if self.compra_id and self.proveedor_id and self.compra.proveedor_id != self.proveedor_id:
            raise ValidationError({"compra": "Esa compra es de otro proveedor."})
