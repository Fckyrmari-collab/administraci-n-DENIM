from django.contrib import admin

from .models import Compra, PagoProveedor, Proveedor
from .utils import pesos

admin.site.site_header = "Administración Denim"
admin.site.site_title = "Taller"
admin.site.index_title = "Panel principal"


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ["nombre", "tipo", "telefono", "col_deuda", "col_pagado", "col_saldo", "activo"]
    list_filter = ["tipo", "activo"]
    search_fields = ["nombre", "nit"]

    @admin.display(description="Total compras / servicios")
    def col_deuda(self, obj):
        return pesos(obj.total_deuda())

    @admin.display(description="Pagado")
    def col_pagado(self, obj):
        return pesos(obj.total_pagado())

    @admin.display(description="Saldo pendiente")
    def col_saldo(self, obj):
        return pesos(obj.saldo_pendiente())


class PagoProveedorInline(admin.TabularInline):
    model = PagoProveedor
    extra = 0
    fields = ["fecha", "monto", "metodo", "nota", "proveedor"]


@admin.register(Compra)
class CompraAdmin(admin.ModelAdmin):
    list_display = ["fecha", "proveedor", "descripcion", "cantidad", "unidad",
                    "col_valor", "col_pagado", "col_saldo"]
    list_filter = ["proveedor", "fecha"]
    search_fields = ["descripcion", "factura", "proveedor__nombre"]
    date_hierarchy = "fecha"
    autocomplete_fields = ["proveedor"]

    @admin.display(description="Valor")
    def col_valor(self, obj):
        return pesos(obj.valor_total)

    @admin.display(description="Pagado")
    def col_pagado(self, obj):
        return pesos(obj.total_pagado())

    @admin.display(description="Saldo")
    def col_saldo(self, obj):
        return pesos(obj.saldo())


@admin.register(PagoProveedor)
class PagoProveedorAdmin(admin.ModelAdmin):
    list_display = ["fecha", "proveedor", "compra", "col_monto", "metodo", "nota"]
    list_filter = ["proveedor", "metodo"]
    date_hierarchy = "fecha"
    autocomplete_fields = ["proveedor"]

    @admin.display(description="Monto")
    def col_monto(self, obj):
        return pesos(obj.monto)
