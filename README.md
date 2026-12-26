# Vinería

Aplicación de vinilería: frontend React + Vite y backend FastAPI con PostgreSQL.

## Requisitos

- Node >= 20.19 (o >= 22.12) y pnpm (`corepack enable`).
- Python 3.11+ con entorno virtual.
- PostgreSQL con la base de datos `inventario_vineria` (nombre exacto).

## Configuración

Copiar la plantilla de entorno del backend y ajustarla (el frontend no requiere variables):

```powershell
Copy-Item backend\.env.example backend\.env
```

En `backend/.env` configurar `DATABASE_URL`:

```env
DATABASE_URL=postgresql+psycopg://USUARIO:PASSWORD@127.0.0.1:5432/inventario_vineria
```

Si el número de WhatsApp sigue siendo el placeholder, los botones permanecen ocultos.

## Instalación

### Windows (PowerShell)

```powershell
cd C:\Proyectos\Vineria
pnpm install --frozen-lockfile
pnpm --dir Frontend install --frozen-lockfile
py -3 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### Linux

```bash
cd /ruta/a/vineria
corepack enable
pnpm install --frozen-lockfile
pnpm --dir Frontend install --frozen-lockfile
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
```

## Base de datos

Si la base no existe, crearla:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE inventario_vineria;"
```

Aplicar las migraciones (solo crean la estructura):

```powershell
backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
```

En Linux usar `backend/.venv/bin/alembic`.

Los productos se gestionan desde el panel de administración; no hay un catálogo
hardcodeado en el repositorio. El primer usuario registrado queda como administrador
y puede crearlos desde ahí.

## Desarrollo

```powershell
pnpm dev
```

- Frontend: http://127.0.0.1:5173
- API: http://127.0.0.1:8000
- El proxy de Vite redirige `/api` al backend.

Verificación:

```powershell
curl.exe http://127.0.0.1:8000/health
curl.exe http://127.0.0.1:5173/api/productos
```

### Pruebas y lint

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
pnpm --dir Frontend run lint
pnpm --dir Frontend run build
```

## Autenticación

El token de sesión viaja en una cookie `HttpOnly`, `SameSite=Strict` (y `Secure`
cuando `APP_ENV=production`), no en `localStorage`. El frontend consulta
`GET /api/sesion/actual` al cargar para hidratar la sesión.

CORS acepta solo los orígenes de `ALLOWED_ORIGINS` y las mutaciones (`POST`,
`PUT`, `PATCH`, `DELETE`) verifican además el `Origin`. En producción configurar:

```env
APP_ENV=production
ALLOWED_ORIGINS=https://TU_DOMINIO
```

Ya no se acepta el encabezado `Authorization: Bearer`: toda autenticación se hace
mediante la cookie de sesión. Si se rota el secreto o se quiere forzar un nuevo
inicio de sesión, invalidar los tokens activos:

```sql
DELETE FROM sesiones;
```

## Build de producción

```powershell
pnpm run build
```

Genera `Frontend/dist`.

## Producción

Plantillas listas en `deploy/`:

- `deploy/nginx/vineria.conf`: sitio nginx con SPA fallback, proxy `/api/` y `/health`.
- `deploy/systemd/vineria-api.service`: uvicorn sin `--reload`, 2 workers, `--proxy-headers`.
- `deploy/systemd/vineria-expirar-pedidos.service` y `.timer`: barrido de pedidos vencidos cada 15 minutos.

### Pasos en un VPS Linux (Ubuntu/Debian)

1. Instalar dependencias del sistema:

```bash
sudo apt update
sudo apt install -y python3-venv python3-dev nginx postgresql postgresql-client certbot python3-certbot-nginx
```

2. Copiar el código a `/var/www/vineria` (sin `node_modules/` ni `backend/.venv/` de Windows) y configurar:

```bash
cd /var/www/vineria
corepack enable
pnpm install --frozen-lockfile
pnpm --dir Frontend install --frozen-lockfile
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
# editar backend/.env con DATABASE_URL, ALLOWED_ORIGINS y límites
```

3. Crear la base `inventario_vineria`, migrar y compilar el frontend:

```bash
sudo -u postgres psql -c 'CREATE DATABASE inventario_vineria;'
backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
pnpm --dir Frontend build
```

Luego iniciar sesión en el panel de administración y cargar los productos desde ahí.

4. Instalar el servicio API:

```bash
sudo cp deploy/systemd/vineria-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vineria-api
sudo systemctl status vineria-api
```

5. Instalar el timer de expiración de pedidos:

```bash
sudo cp deploy/systemd/vineria-expirar-pedidos.service deploy/systemd/vineria-expirar-pedidos.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vineria-expirar-pedidos.timer
sudo systemctl list-timers vineria-expirar-pedidos.timer
```

6. Instalar nginx:

```bash
sudo cp deploy/nginx/vineria.conf /etc/nginx/sites-available/vineria
sudo ln -s /etc/nginx/sites-available/vineria /etc/nginx/sites-enabled/vineria
sudo nginx -t && sudo systemctl reload nginx
```

7. HTTPS con Let's Encrypt (requiere dominio apuntando al VPS y puertos 80/443 abiertos):

```bash
sudo certbot --nginx -d TU_DOMINIO -d www.TU_DOMINIO
sudo certbot renew --dry-run
```

### Concurrencia y endurecimiento

- **Pool DB**: `DB_POOL_SIZE` y `DB_MAX_OVERFLOW` por proceso. Dimensionar para que `workers * (DB_POOL_SIZE + DB_MAX_OVERFLOW) < max_connections` de PostgreSQL.
- **Rate limit**: `RATE_LIMIT_INGRESO`, `RATE_LIMIT_REGISTRO` y `RATE_LIMIT_ADMIN` (slowapi). Detrás de nginx, uvicorn debe ejecutarse con `--proxy-headers --forwarded-allow-ips 127.0.0.1` y nginx debe sobrescribir `X-Forwarded-For` con `$remote_addr` (configurado en `deploy/nginx/vineria.conf`).
- **Fail-fast**: con `APP_ENV=production` el backend exige `DATABASE_URL` y `ALLOWED_ORIGINS`, y rechaza orígenes de desarrollo.
- **Auditoría**: altas, ediciones y bajas de productos, y confirmaciones, cancelaciones y expiraciones de pedidos se registran en `auditoria_admin` (con `pedido_id` en los eventos de pedido). `POST /api/salir/todas` cierra todas las sesiones del usuario.
- **Permisos**: `chmod 600 backend/.env` en el servidor. Auditar dependencias con `pnpm audit` y `pip-audit`.
- **Registro**: maneja `IntegrityError` para devolver 409 ante carreras por email duplicado. Si `AUTO_ADMIN_PRIMER_USUARIO=true` (por defecto), el primer usuario registrado en una base vacía se crea como administrador y se inicia su sesión; los siguientes se crean como usuarios normales. Desactivar con `AUTO_ADMIN_PRIMER_USUARIO=false` en producción cuando ya exista un admin (la promoción manual sigue siendo posible por SQL).
- **Email de bienvenida** (opcional): al registrar un usuario se puede enviar una notificación por SMTP (Gmail). Configurar `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_USE_TLS` y `EMAIL_NOTIFICACIONES=true` en `backend/.env`. Para Gmail usar una **contraseña de aplicación** (requiere 2FA), no la contraseña normal. Si la configuración falta o el envío falla, el registro se completa igual.
- **Productos**: respuesta con `Cache-Control: no-store` para que los cambios del
  panel de administración y las ventas se reflejen sin demora por caché.
- **Pedidos**: `GET /api/pedidos` y `PATCH /api/pedidos/{id}` permiten al administrador
  confirmar o cancelar pedidos desde el panel; cancelar devuelve el stock reservado.
  El mensaje de WhatsApp empieza por `Código de pedido: XXXX` para que la referencia
  no se recorte en el enlace. Los pedidos `pendiente` con más de `PEDIDO_EXPIRA_HORAS`
  (24 h por defecto) se expiran automáticamente y devuelven su stock al catálogo:
  se barren antes de listar, crear o gestionar pedidos, y también en segundo plano
  mediante `vineria-expirar-pedidos.timer`. Si un pedido venció al confirmarlo, la
  API responde `409` y el stock ya fue devuelto.
- **CORS**: configurar `ALLOWED_ORIGINS` con el dominio HTTPS de producción.
