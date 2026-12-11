from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

from finanzas.models import Proveedor

from .models import Corte, Marca


def _contexto(request, titulo, **extra):
    ctx = admin.site.each_context(request)
    ctx.update({"title": titulo, **extra})
    return ctx


@staff_member_required
def estado_cortes(request):
    estado = request.GET.get("estado", "")
    cortes = Corte.objects.select_related("referencia__marca").prefetch_related(
        "tallas", "envios_tintoreria", "entregas"
    )
    if estado:
        cortes = cortes.filter(estado=estado)
    filas = []
    for c in cortes:
        envio = c.envios_tintoreria.first()
        filas.append({
            "corte": c,
            "tallas": ", ".join(f"T{t.talla}: {t.cantidad}" for t in c.tallas.all()),
            "total": c.cantidad_total(),
            "tintoreria": envio.estado() if envio else "—",
            "entregados": c.cantidad_entregada(),
            "faltantes": c.faltantes(),
            "saldo": c.saldo_por_cobrar(),
        })
    return render(request, "reportes/cortes.html", _contexto(
        request, "Estado de los cortes", filas=filas, estados=Corte.ESTADOS, estado=estado,
    ))


@staff_member_required
def cuentas(request):
    proveedores = [
        {"p": p, "deuda": p.total_deuda(), "pagado": p.total_pagado(), "saldo": p.saldo_pendiente()}
        for p in Proveedor.objects.all()
    ]
    marcas = []
    for m in Marca.objects.all():
        cortes = list(m.cortes_qs())
        marcas.append({
            "m": m,
            "a_cobrar": sum(c.valor_a_cobrar() for c in cortes),
            "faltantes": sum(c.descuento_faltantes() for c in cortes),
            "pagado": sum(c.total_pagado_marca() for c in cortes),
            "saldo": sum(c.saldo_por_cobrar() for c in cortes),
        })
    return render(request, "reportes/cuentas.html", _contexto(
        request, "Cuentas: lo que debemos y lo que nos deben",
        proveedores=proveedores, marcas=marcas,
        total_debemos=sum(p["saldo"] for p in proveedores),
        total_nos_deben=sum(m["saldo"] for m in marcas),
    ))
