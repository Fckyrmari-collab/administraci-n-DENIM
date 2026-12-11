from django.contrib import admin

from finanzas.utils import pesos

from .models import (
    Corte,
    CorteTalla,
    EntregaMarca,
    EnvioTintoreria,
    Marca,
    PagoMarca,
    Referencia,
)


class ReferenciaInline(admin.TabularInline):
    model = Referencia
    extra = 0


@admin.register(Marca)
class MarcaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "contacto", "telefono", "col_saldo"]
    search_fields = ["nombre", "nit"]
    inlines = [ReferenciaInline]

    @admin.display(description="Saldo por cobrar")
    def col_saldo(self, obj):
        return pesos(obj.saldo_por_cobrar())


@admin.register(Referencia)
class ReferenciaAdmin(admin.ModelAdmin):
    list_display = ["codigo", "marca", "descripcion"]
    list_filter = ["marca"]
    search_fields = ["codigo", "descripcion", "marca__nombre"]


class CorteTallaInline(admin.TabularInline):
    model = CorteTalla
    extra = 3


class EnvioTintoreriaInline(admin.TabularInline):
    model = EnvioTintoreria
    extra = 0
    fields = ["tintoreria", "fecha_envio", "cantidad_enviada", "fecha_devolucion",
              "cantidad_devuelta", "col_estado", "valor_cobrado"]
    readonly_fields = ["col_estado"]

    @admin.display(description="Estado")
    def col_estado(self, obj):
        return obj.estado() if obj.pk else "—"


class EntregaMarcaInline(admin.TabularInline):
    model = EntregaMarca
    extra = 0


class PagoMarcaInline(admin.TabularInline):
    model = PagoMarca
    extra = 0


@admin.register(Corte)
class CorteAdmin(admin.ModelAdmin):
    list_display = ["numero", "referencia", "col_marca", "fecha", "estado", "col_total",
                    "col_entregados", "col_faltantes", "col_saldo"]
    list_filter = ["estado", "referencia__marca"]
    search_fields = ["numero", "referencia__codigo", "referencia__marca__nombre"]
    date_hierarchy = "fecha"
    autocomplete_fields = ["referencia"]
    inlines = [CorteTallaInline, EnvioTintoreriaInline, EntregaMarcaInline, PagoMarcaInline]
    readonly_fields = ["resumen"]
    fieldsets = [
        (None, {"fields": ["numero", "referencia", "fecha", "estado", "observaciones"]}),
        ("Dinero con la marca", {"fields": ["precio_unitario", "valor_faltante"]}),
        ("Resumen", {"fields": ["resumen"]}),
    ]

    @admin.display(description="Marca")
    def col_marca(self, obj):
        return obj.referencia.marca

    @admin.display(description="Total")
    def col_total(self, obj):
        return obj.cantidad_total()

    @admin.display(description="Entregados")
    def col_entregados(self, obj):
        return obj.cantidad_entregada()

    @admin.display(description="Faltantes")
    def col_faltantes(self, obj):
        return obj.faltantes() or "—"

    @admin.display(description="Por cobrar")
    def col_saldo(self, obj):
        return pesos(obj.saldo_por_cobrar())

    @admin.display(description="Resumen del corte")
    def resumen(self, obj):
        if not obj.pk:
            return "Guarde el corte para ver el resumen."
        return (
            f"Total: {obj.cantidad_total()} · Entregados: {obj.cantidad_entregada()} · "
            f"Pendientes: {obj.pendientes_por_entregar()} · "
            f"Faltantes en tintorería: {obj.faltantes_tintoreria()} | "
            f"A cobrar: {pesos(obj.valor_a_cobrar())} · "
            f"Descuento faltantes: {pesos(obj.descuento_faltantes())} · "
            f"Pagado por la marca: {pesos(obj.total_pagado_marca())} · "
            f"Saldo: {pesos(obj.saldo_por_cobrar())} | "
            f"Mano de obra: {pesos(obj.costo_mano_de_obra())}"
        )


@admin.register(CorteTalla)
class CorteTallaAdmin(admin.ModelAdmin):
    # Necesario para el buscador al registrar producción y arreglos
    search_fields = ["corte__numero", "corte__referencia__codigo", "talla"]
    list_display = ["corte", "talla", "cantidad"]

    def has_module_permission(self, request):
        return False  # no se muestra en el menú; se maneja dentro del corte


@admin.register(EnvioTintoreria)
class EnvioTintoreriaAdmin(admin.ModelAdmin):
    list_display = ["corte", "tintoreria", "fecha_envio", "cantidad_enviada",
                    "fecha_devolucion", "cantidad_devuelta", "col_estado", "col_valor"]
    list_filter = ["tintoreria"]
    search_fields = ["corte__numero"]
    autocomplete_fields = ["corte"]

    @admin.display(description="Estado")
    def col_estado(self, obj):
        return obj.estado()

    @admin.display(description="Cobro tintorería")
    def col_valor(self, obj):
        return pesos(obj.valor_cobrado)


@admin.register(PagoMarca)
class PagoMarcaAdmin(admin.ModelAdmin):
    list_display = ["fecha", "corte", "col_marca", "col_monto", "nota"]
    list_filter = ["corte__referencia__marca"]
    date_hierarchy = "fecha"
    autocomplete_fields = ["corte"]

    @admin.display(description="Marca")
    def col_marca(self, obj):
        return obj.corte.marca

    @admin.display(description="Monto")
    def col_monto(self, obj):
        return pesos(obj.monto)
