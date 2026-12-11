# Taller de Jeans · Sistema administrativo

Sistema para un taller de confección de jeans que trabaja por maquila para marcas.

- **Cortes** por referencia y talla, con su estado (corte → confección → tintorería → terminación → entregado).
- **Tintorería externa**: lo que se envía, lo que devuelve, los faltantes y lo que cobra.
- **Marcas**: lo que se entrega, lo que pagan y lo que cobran por pantalones faltantes.
- **Proveedores** de tela e insumos: compras, abonos y saldo pendiente.
- **Operarios y máquinas**: quién maneja cada máquina (plana, cerradora, collarín...).
- **Registro de producción**: qué operaria hizo qué corte, qué talla y qué operación.
- **Arreglos**: cuántos le llegaron a cada operaria y cuántos se le descuentan.
- **Liquidación quincenal** a destajo, descargable para Excel.

Hecho con Python + Django. En tu computador usa SQLite; en la nube, PostgreSQL.

---

## 1. Correrlo en tu computador

Necesitas Python 3.11 o más nuevo.

```bash
# 1. Entrar a la carpeta del proyecto
cd taller_jeans

# 2. Crear un entorno virtual y activarlo
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac / Linux

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Crear la base de datos
python manage.py migrate

# 5. Crear el rol "Administradora"
python manage.py crear_roles

# 6. Crear tu usuario administrador
python manage.py createsuperuser

# 7. (Opcional) Cargar datos de ejemplo para ver cómo funciona
python manage.py cargar_demo

# 8. Encender el servidor
python manage.py runserver
```

Abre http://127.0.0.1:8000 y entra con tu usuario.

Para correr las pruebas automáticas: `python manage.py test`

## 2. Crear el usuario de la administradora

1. Entra como administrador → **Usuarios** → **Añadir**.
2. Ponle usuario y contraseña.
3. En la siguiente pantalla marca **Es staff** y en **Grupos** agrégale **Administradora**.

Así ella puede registrar todo, pero no puede crear ni borrar usuarios.

## 3. Cómo se usa en el día a día

| Cuando… | Se hace en… |
|---|---|
| Llega un corte nuevo | **Cortes → Añadir**: número, referencia, tallas y cantidades, precio por pantalón |
| Una operaria termina una tanda | **Registros de producción → Añadir**: operaria, corte y talla, operación, cantidad |
| Se manda el corte a tintorería | Dentro del corte, en **Envíos a tintorería**: cantidad enviada |
| La tintorería devuelve | Mismo envío: cantidad entregada (el sistema calcula los faltantes) |
| Se entrega a la marca | Dentro del corte, en **Entregas a la marca**; al final, poner el estado **Entregado** |
| Llega un arreglo | **Reportes → ¿De quién es este pantalón?** → luego **Registrar un arreglo** |
| Se da un vale o se paga | **Pagos y anticipos a operarios** (indicando a qué quincena corresponde) |
| Fin de quincena | **Reportes → Liquidación quincenal** → **Descargar para Excel** |

## 4. Publicarlo en la nube (producción)

Variables de entorno que hay que configurar en el servidor:

| Variable | Ejemplo |
|---|---|
| `SECRET_KEY` | una clave larga y aleatoria |
| `DEBUG` | `0` |
| `ALLOWED_HOSTS` | `taller.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://taller.onrender.com` |
| `DATABASE_URL` | la URL de PostgreSQL que da el proveedor |

Comandos:
- Construcción: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
- Inicio: `gunicorn config.wsgi`

**No** uses `cargar_demo` en producción.

## Estructura

```
config/       Configuración y rutas
finanzas/     Proveedores, compras y pagos a proveedores
produccion/   Marcas, referencias, cortes, tallas, tintorería, entregas y pagos de marcas
personal/     Operarios, máquinas, operaciones, producción, arreglos, pagos y liquidación
templates/    Pantallas de reportes
```
