from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase

from finanzas.models import Compra, PagoProveedor, Proveedor
from finanzas.utils import pesos, rango_quincena
from produccion.models import Corte, CorteTalla, EntregaMarca, EnvioTintoreria, Marca, PagoMarca, Referencia

from .models import Arreglo, Operacion, Operario, PagoOperario, RegistroProduccion, liquidar


class Base(TestCase):
    def setUp(self):
        marca = Marca.objects.create(nombre="M")
        ref = Referencia.objects.create(marca=marca, codigo="237")
        self.corte = Corte.objects.create(numero="1", referencia=ref, precio_unitario=9000,
                                          valor_faltante=30000)
        self.t32 = CorteTalla.objects.create(corte=self.corte, talla="32", cantidad=300)
        self.t34 = CorteTalla.objects.create(corte=self.corte, talla="34", cantidad=300)
        self.op = Operacion.objects.create(nombre="Bolsillos", tipo_maquina="plana", tarifa=250)
        self.marcela = Operario.objects.create(nombre="Marcela")


class LiquidacionTests(Base):
    def test_liquidacion_quincena(self):
        d = date(2026, 12, 5)
        RegistroProduccion.objects.create(operario=self.marcela, corte_talla=self.t32,
                                          operacion=self.op, cantidad=200, fecha=d)
        # Producción de la otra quincena no debe contar
        RegistroProduccion.objects.create(operario=self.marcela, corte_talla=self.t34,
                                          operacion=self.op, cantidad=100, fecha=date(2026, 12, 20))
        Arreglo.objects.create(corte_talla=self.t32, operario=self.marcela, operacion=self.op,
                               cantidad=10, cantidad_descontada=1, fecha=d)
        PagoOperario.objects.create(operario=self.marcela, tipo="anticipo", monto=10000,
                                    anio=2026, mes=12, quincena=1)
        PagoOperario.objects.create(operario=self.marcela, tipo="pago", monto=20000,
                                    anio=2026, mes=12, quincena=1, fecha=date(2026, 12, 16))
        r = liquidar(self.marcela, 2026, 12, 1)
        self.assertEqual(r["producido"], 50000)       # 200 x 250
        self.assertEqual(r["descuentos"], 250)        # 1 x 250
        self.assertEqual(r["neto"], 50000 - 250 - 10000)
        self.assertEqual(r["saldo"], 50000 - 250 - 10000 - 20000)

    def test_tarifa_historica(self):
        reg = RegistroProduccion.objects.create(operario=self.marcela, corte_talla=self.t32,
                                                operacion=self.op, cantidad=10)
        self.op.tarifa = 400
        self.op.save()
        reg.refresh_from_db()
        self.assertEqual(reg.valor(), 2500)  # sigue con la tarifa de 250

    def test_rango_quincena(self):
        self.assertEqual(rango_quincena(2026, 2, 2), (date(2026, 2, 16), date(2026, 2, 28)))
        self.assertEqual(pesos(1234567), "$ 1.234.567")


class CuentasTests(Base):
    def test_corte_faltantes_y_cobro(self):
        tinto = Proveedor.objects.create(nombre="T", tipo="tintoreria")
        envio = EnvioTintoreria.objects.create(corte=self.corte, tintoreria=tinto,
                                               cantidad_enviada=600, cantidad_devuelta=584,
                                               valor_cobrado=100000)
        self.assertEqual(envio.faltantes(), 16)
        self.assertEqual(envio.estado(), "Con faltantes (16)")
        EntregaMarca.objects.create(corte=self.corte, cantidad=584)
        PagoMarca.objects.create(corte=self.corte, monto=1_000_000)
        self.assertEqual(self.corte.faltantes(), 0)  # aún no se marca como entregado
        self.corte.estado = "entregado"
        self.corte.save()
        self.assertEqual(self.corte.faltantes(), 16)
        esperado = 584 * 9000 - 16 * 30000 - 1_000_000
        self.assertEqual(self.corte.saldo_por_cobrar(), esperado)
        PagoProveedor.objects.create(proveedor=tinto, monto=40000)
        self.assertEqual(tinto.saldo_pendiente(), 60000)

    def test_saldo_compra(self):
        p = Proveedor.objects.create(nombre="Tela", tipo="tela")
        c = Compra.objects.create(proveedor=p, descripcion="x", cantidad=1, valor_total=500)
        PagoProveedor.objects.create(proveedor=p, compra=c, monto=200)
        self.assertEqual(c.saldo(), 300)
        self.assertEqual(p.saldo_pendiente(), 300)


class PantallasTests(Base):
    def test_paginas_cargan(self):
        User.objects.create_superuser("admin", "a@a.co", "clave-segura-123")
        self.client.login(username="admin", password="clave-segura-123")
        RegistroProduccion.objects.create(operario=self.marcela, corte_talla=self.t32,
                                          operacion=self.op, cantidad=5)
        for url in ["/admin/", "/reportes/liquidacion/", "/reportes/liquidacion/?formato=csv",
                    f"/reportes/liquidacion/{self.marcela.pk}/",
                    "/reportes/responsable/?corte=1&talla=32", "/reportes/cortes/",
                    "/reportes/cuentas/", "/admin/produccion/corte/",
                    f"/admin/produccion/corte/{self.corte.pk}/change/",
                    "/admin/personal/registroproduccion/", "/admin/personal/registroproduccion/add/",
                    "/admin/finanzas/proveedor/", "/admin/produccion/marca/",
                    "/admin/personal/arreglo/add/"]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
        resp = self.client.get("/reportes/responsable/?corte=1&talla=32")
        self.assertContains(resp, "Marcela")
