from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

from personal import views as personal_views
from produccion import views as produccion_views

urlpatterns = [
    path("", RedirectView.as_view(url="/admin/", permanent=False)),
    path("reportes/liquidacion/", personal_views.liquidacion, name="liquidacion"),
    path("reportes/liquidacion/<int:pk>/", personal_views.liquidacion_operario,
         name="liquidacion_operario"),
    path("reportes/responsable/", personal_views.responsable, name="responsable"),
    path("reportes/cortes/", produccion_views.estado_cortes, name="estado_cortes"),
    path("reportes/cuentas/", produccion_views.cuentas, name="cuentas"),
    path("admin/", admin.site.urls),
]
