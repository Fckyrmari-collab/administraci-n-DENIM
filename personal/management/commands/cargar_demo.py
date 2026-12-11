"""Carga datos de ejemplo para ver el sistema funcionando. NO usar en producción."""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from finanzas.models import Compra, PagoProveedor, Proveedor
from personal.models import (
    Arreglo,
    Maquina,
    Operacion,
    Operario,
    PagoOperario,
    RegistroProduccion,
)
from produccion.models import (
    Corte,
    CorteTalla,
    EntregaMarca,
    EnvioTintoreria,
    Marca,
    PagoMarca,
    Referencia,
)


class Command(BaseCommand):
    help = "Carga datos de ejemplo (marcas, cortes, operarios, producción)."

    def handle(self, *args, **options):
        hoy = timezone.localdate()
        inicio_q = hoy.replace(day=1 if hoy.day <= 15 else 16)

        # Proveedores
        tela = Proveedor.objects.create(nombre="Textiles Ejemplo", tipo="tela")
        tinto = Proveedor.objects.create(nombre="Tintorería Ejemplo", tipo="tintoreria")
        compra = Compra.objects.create(proveedor=tela, descripcion="Tela índigo 12 oz",
                                       cantidad=900, unidad="metros", valor_total=9_000_000)
        PagoProveedor.objects.create(proveedor=tela, compra=compra, monto=5_000_000)

        # Marca, referencias y cortes
        marca = Marca.objects.create(nombre="Marca Ejemplo")
        ref237 = Referencia.objects.create(marca=marca, codigo="237", descripcion="Jean skinny dama")
        ref324 = Referencia.objects.create(marca=marca, codigo="324", descripcion="Jean clásico")
        c1 = Corte.objects.create(numero="1001", referencia=ref237, estado="entregado",
                                  precio_unitario=9_000, valor_faltante=35_000,
                                  fecha=inicio_q)
        c2 = Corte.objects.create(numero="1002", referencia=ref324, estado="tintoreria",
                                  precio_unitario=8_500, valor_faltante=30_000,
                                  fecha=inicio_q)
        tallas1 = {t: CorteTalla.objects.create(corte=c1, talla=t, cantidad=n)
                   for t, n in [("30", 150), ("32", 200), ("34", 150), ("36", 100)]}
        tallas2 = {t: CorteTalla.objects.create(corte=c2, talla=t, cantidad=n)
                   for t, n in [("30", 100), ("32", 150), ("34", 100)]}

        EnvioTintoreria.objects.create(corte=c1, tintoreria=tinto, cantidad_enviada=600,
                                       cantidad_devuelta=584, fecha_devolucion=hoy,
                                       valor_cobrado=2_400_000)
        EnvioTintoreria.objects.create(corte=c2, tintoreria=tinto, cantidad_enviada=350)
        EntregaMarca.objects.create(corte=c1, cantidad=584, remision="R-001")
        PagoMarca.objects.create(corte=c1, monto=3_000_000)

        # Operaciones
        ops = {n: Operacion.objects.create(nombre=n, tipo_maquina=t, tarifa=v) for n, t, v in [
            ("Pegar bolsillos traseros", "plana", 250),
            ("Pespunte dos agujas", "dos_agujas", 200),
            ("Cerrar costados", "cerradora", 300),
            ("Empretinar", "empretinadora", 350),
            ("Collarín (dobladillo)", "collarin", 150),
            ("Presillar", "presilladora", 100),
            ("Terminación y despeluzado", "manual", 120),
        ]}

        # Operarios y máquinas
        personas = {}
        for nombre, maquina, tipo in [
            ("Marcela Gómez", "Plana 1", "plana"),
            ("Juanita Rojas", "Plana 2", "plana"),
            ("Ana Martínez", "Collarín 1", "collarin"),
            ("Javier Pérez", "Cerradora 1", "cerradora"),
            ("Luis Torres", "Empretinadora 1", "empretinadora"),
        ]:
            op = Operario.objects.create(nombre=nombre, fecha_ingreso=hoy - timedelta(days=200))
            Maquina.objects.create(tipo=tipo, codigo=maquina, operario=op)
            personas[nombre.split()[0]] = op

        # Producción: Marcela tallas 32 y 34, Juanita tallas 30 y 36, etc.
        def reg(persona, ct, op, cant):
            RegistroProduccion.objects.create(operario=personas[persona], corte_talla=ct,
                                              operacion=ops[op], cantidad=cant, fecha=inicio_q)

        reg("Marcela", tallas1["32"], "Pegar bolsillos traseros", 200)
        reg("Marcela", tallas1["34"], "Pegar bolsillos traseros", 150)
        reg("Juanita", tallas1["30"], "Pegar bolsillos traseros", 150)
        reg("Juanita", tallas1["36"], "Pegar bolsillos traseros", 100)
        for ct in tallas1.values():
            reg("Javier", ct, "Cerrar costados", ct.cantidad)
            reg("Ana", ct, "Collarín (dobladillo)", ct.cantidad)
            reg("Luis", ct, "Empretinar", ct.cantidad)
        reg("Marcela", tallas2["32"], "Pegar bolsillos traseros", 150)
        reg("Juanita", tallas2["30"], "Pegar bolsillos traseros", 100)

        # Arreglos: a Marcela le llegaron 10 de la talla 32, se le descuenta 1
        Arreglo.objects.create(corte_talla=tallas1["32"], operario=personas["Marcela"],
                               operacion=ops["Pegar bolsillos traseros"], cantidad=10,
                               cantidad_descontada=1, fecha=inicio_q)

        PagoOperario.objects.create(operario=personas["Marcela"], tipo="anticipo", monto=50_000,
                                    fecha=inicio_q)
        self.stdout.write(self.style.SUCCESS("Datos de ejemplo cargados."))
