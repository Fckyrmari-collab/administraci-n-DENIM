import csv

from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from finanzas.utils import quincena_de, rango_quincena
from produccion.models import CorteTalla

from .models import Operario, PagoOperario, RegistroProduccion, liquidar


def _periodo(request):
    anio, mes, q = quincena_de(timezone.localdate())
    try:
        anio = int(request.GET.get("anio", anio))
        mes = int(request.GET.get("mes", mes))
        q = int(request.GET.get("q", q))
    except ValueError:
        pass
    q = 1 if q not in (1, 2) else q
    mes = min(max(mes, 1), 12)
    return anio, mes, q


def _contexto(request, titulo, **extra):
    ctx = admin.site.each_context(request)
    ctx.update({"title": titulo, **extra})
    return ctx


@staff_member_required
def liquidacion(request):
    anio, mes, q = _periodo(request)
    filas = []
    for op in Operario.objects.filter(activo=True):
        datos = liquidar(op, anio, mes, q)
        if datos["prendas"] or datos["anticipos"] or datos["pagado"] or datos["descuentos"]:
            filas.append(datos)
    totales = {
        k: sum(f[k] for f in filas)
        for k in ["prendas", "producido", "descuentos", "anticipos", "neto", "pagado", "saldo"]
    }

    if request.GET.get("formato") == "csv":
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="liquidacion_{anio}_{mes:02d}_q{q}.csv"'
        resp.write("﻿")  # para que Excel lea bien las tildes
        w = csv.writer(resp, delimiter=";")
        w.writerow(["Operario", "Cédula", "Prendas", "Producido", "Descuento arreglos",
                    "Anticipos", "Neto", "Pagado", "Saldo por pagar"])
        for f in filas:
            w.writerow([f["operario"].nombre, f["operario"].documento, f["prendas"], f["producido"],
                        f["descuentos"], f["anticipos"], f["neto"], f["pagado"], f["saldo"]])
        return resp

    inicio, fin = rango_quincena(anio, mes, q)
    return render(request, "reportes/liquidacion.html", _contexto(
        request, "Liquidación quincenal",
        filas=filas, totales=totales, anio=anio, mes=mes, q=q, inicio=inicio, fin=fin,
        meses=PagoOperario.MESES,
    ))


@staff_member_required
def liquidacion_operario(request, pk):
    anio, mes, q = _periodo(request)
    op = get_object_or_404(Operario, pk=pk)
    datos = liquidar(op, anio, mes, q)
    return render(request, "reportes/liquidacion_operario.html", _contexto(
        request, f"Liquidación de {op.nombre}", d=datos, anio=anio, mes=mes, q=q,
    ))


@staff_member_required
def responsable(request):
    """¿De quién es este arreglo? Busca por corte o referencia y talla."""
    corte = request.GET.get("corte", "").strip()
    referencia = request.GET.get("referencia", "").strip()
    talla = request.GET.get("talla", "").strip()
    registros = None
    if corte or referencia:
        registros = RegistroProduccion.objects.select_related(
            "operario", "operacion", "maquina", "corte_talla__corte__referencia__marca"
        )
        if corte:
            registros = registros.filter(corte_talla__corte__numero__iexact=corte)
        if referencia:
            registros = registros.filter(corte_talla__corte__referencia__codigo__iexact=referencia)
        if talla:
            registros = registros.filter(corte_talla__talla__iexact=talla)
        registros = registros.order_by("corte_talla__corte__numero", "corte_talla__talla",
                                       "operacion__nombre")
    tallas = sorted(set(CorteTalla.objects.values_list("talla", flat=True)))
    return render(request, "reportes/responsable.html", _contexto(
        request, "¿De quién es este pantalón?",
        registros=registros, corte=corte, referencia=referencia, talla=talla, tallas=tallas,
    ))
