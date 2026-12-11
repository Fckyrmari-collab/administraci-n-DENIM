from django.contrib import admin

from finanzas.utils import pesos

from .models import Arreglo, Maquina, Operacion, Operario, PagoOperario, RegistroProduccion


class MaquinaInline(admin.TabularInline):
    model = Maquina
    extra = 0
    fields = ["tipo", "codigo", "activa"]


@admin.register(Operario)
class OperarioAdmin(admin.ModelAdmin):
    list_display = ["nombre", "documento", "telefono", "col_maquinas", "activo"]
    list_filter = ["activo", "maquinas__tipo"]
    search_fields = ["nombre", "documento"]
    inlines = [MaquinaInline]

    @admin.display(description="Máquinas")
    def col_maquinas(self, obj):
        return ", ".join(m.codigo for m in obj.maquinas.all()) or "—"


@admin.register(Maquina)
class MaquinaAdmin(admin.ModelAdmin):
    list_display = ["codigo", "tipo", "operario", "activa"]
    list_filter = ["tipo", "activa"]
    search_fields = ["codigo", "operario__nombre"]
    autocomplete_fields = ["operario"]
    list_editable = ["operario", "activa"]


@admin.register(Operacion)
class OperacionAdmin(admin.ModelAdmin):
    list_display = ["nombre", "tipo_maquina", "col_tarifa", "activa"]
    list_filter = ["tipo_maquina", "activa"]
    search_fields = ["nombre"]

    @admin.display(description="Tarifa por prenda")
    def col_tarifa(self, obj):
        return pesos(obj.tarifa)


@admin.register(RegistroProduccion)
class RegistroProduccionAdmin(admin.ModelAdmin):
    list_display = ["fecha", "operario", "col_corte", "col_ref", "col_talla", "operacion",
                    "maquina", "cantidad", "col_valor"]
    list_filter = ["operario", "operacion", "corte_talla__talla", "fecha"]
    search_fields = ["operario__nombre", "corte_talla__corte__numero",
                     "corte_talla__corte__referencia__codigo"]
    date_hierarchy = "fecha"
    autocomplete_fields = ["operario", "corte_talla", "operacion", "maquina"]
    readonly_fields = []

    @admin.display(description="Corte")
    def col_corte(self, obj):
        return obj.corte_talla.corte.numero

    @admin.display(description="Ref.")
    def col_ref(self, obj):
        return obj.corte_talla.corte.referencia.codigo

    @admin.display(description="Talla")
    def col_talla(self, obj):
        return obj.corte_talla.talla

    @admin.display(description="Valor")
    def col_valor(self, obj):
        return pesos(obj.valor())


@admin.register(Arreglo)
class ArregloAdmin(admin.ModelAdmin):
    list_display = ["fecha", "operario", "corte_talla", "operacion", "cantidad",
                    "cantidad_descontada", "col_descuento"]
    list_filter = ["operario", "fecha"]
    search_fields = ["operario__nombre", "corte_talla__corte__numero"]
    date_hierarchy = "fecha"
    autocomplete_fields = ["operario", "corte_talla", "operacion"]

    @admin.display(description="Descuento")
    def col_descuento(self, obj):
        return pesos(obj.descuento())


@admin.register(PagoOperario)
class PagoOperarioAdmin(admin.ModelAdmin):
    list_display = ["fecha", "operario", "tipo", "col_monto", "mes", "quincena", "anio", "nota"]
    list_filter = ["tipo", "anio", "mes", "quincena", "operario"]
    search_fields = ["operario__nombre"]
    autocomplete_fields = ["operario"]

    @admin.display(description="Monto")
    def col_monto(self, obj):
        return pesos(obj.monto)
