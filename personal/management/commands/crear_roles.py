from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crea el rol 'Administradora' con permiso sobre todo el sistema (menos usuarios)."

    def handle(self, *args, **options):
        grupo, _ = Group.objects.get_or_create(name="Administradora")
        permisos = Permission.objects.filter(
            content_type__app_label__in=["finanzas", "produccion", "personal"]
        )
        grupo.permissions.set(permisos)
        self.stdout.write(self.style.SUCCESS(
            f"Rol 'Administradora' listo con {permisos.count()} permisos."
        ))
