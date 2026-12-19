import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from db_models import AuditoriaAdminDB, ProductoDB, SesionDB, UsuarioDB
from mailer import enviar_email_bienvenida
from models import (
    Producto,
    ProductoCrear,
    SesionIniciada,
    Usuario,
    UsuarioCrear,
    UsuarioIngreso,
)

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
ES_PRODUCCION = APP_ENV in {"prod", "production"}
ES_DESARROLLO = APP_ENV in {"dev", "development", "local"}

_ORIGENES_DEV = ["http://localhost:5173", "http://127.0.0.1:5173"]
_origenes_configurados = os.getenv("ALLOWED_ORIGINS")

if ES_PRODUCCION and not _origenes_configurados:
    raise RuntimeError("ALLOWED_ORIGINS es obligatoria cuando APP_ENV=production")

ORIGENES_PERMITIDOS = (
    [origen.strip() for origen in _origenes_configurados.split(",") if origen.strip()]
    if _origenes_configurados
    else _ORIGENES_DEV
)

if ES_PRODUCCION and any(
    "localhost" in origen or "127.0.0.1" in origen
    for origen in ORIGENES_PERMITIDOS
):
    raise RuntimeError("ALLOWED_ORIGINS no puede incluir orÃ­genes de desarrollo en producciÃ³n")

LIMITE_INGRESO = os.getenv("RATE_LIMIT_INGRESO", "10/minute")
LIMITE_REGISTRO = os.getenv("RATE_LIMIT_REGISTRO", "5/minute")
LIMITE_ADMIN = os.getenv("RATE_LIMIT_ADMIN", "30/minute")
DURACION_SESION_HORAS = int(os.getenv("SESSION_HOURS", "72"))
AUTO_ADMIN_PRIMER_USUARIO = os.getenv("AUTO_ADMIN_PRIMER_USUARIO", "true").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
BLOQUEO_PRIMER_USUARIO = 861001

COOKIE_SESION = "vineria_sesion"
RUTA_COOKIE = "/api"
ORIGENES_NORMALIZADOS = [origen.rstrip("/") for origen in ORIGENES_PERMITIDOS]


def _clave_rate_limit(request: Request) -> str:
    # Uvicorn reescribe client.host desde X-Forwarded-For sÃ³lo si el proxy es de confianza
    # (--proxy-headers --forwarded-allow-ips 127.0.0.1). No leer el header directamente:
    # un cliente que llegue al puerto 8000 podrÃ­a falsificarlo para evadir el lÃ­mite.
    if request.client and request.client.host:
        return request.client.host
    return "desconocido"


limiter = Limiter(key_func=_clave_rate_limit)
app = FastAPI(title="MI API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES_PERMITIDOS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"],
)


@app.middleware("http")
async def verificar_origen_csrf(request: Request, call_next):
    """Defensa en profundidad: las mutaciones con cookie deben venir del mismo sitio."""
    if (
        request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and request.url.path.startswith("/api/")
    ):
        origen = request.headers.get("origin")
        if origen is not None:
            if origen.rstrip("/") not in ORIGENES_NORMALIZADOS:
                return JSONResponse(
                    status_code=403, content={"detail": "Origen no permitido"}
                )
        else:
            sitio = request.headers.get("sec-fetch-site")
            if sitio is not None and sitio not in {"same-origin", "none"}:
                return JSONResponse(
                    status_code=403, content={"detail": "Origen no permitido"}
                )
    return await call_next(request)


_ITERACIONES_HASH = 100_000


def _crear_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _ITERACIONES_HASH
    )
    return f"{salt.hex()}${digest.hex()}"


def _verificar_hash(password: str, almacenado: str) -> bool:
    salt_hex, digest_hex = almacenado.split("$", 1)
    calculado = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        _ITERACIONES_HASH,
    )
    return secrets.compare_digest(calculado, bytes.fromhex(digest_hex))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _establecer_cookie_sesion(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_SESION,
        token,
        max_age=DURACION_SESION_HORAS * 3600,
        httponly=True,
        secure=not ES_DESARROLLO,
        samesite="strict",
        path=RUTA_COOKIE,
    )


def _crear_sesion(db: Session, usuario_id: int) -> str:
    ahora = datetime.now(timezone.utc)
    db.execute(delete(SesionDB).where(SesionDB.expira_en <= ahora))
    token = secrets.token_urlsafe(32)
    sesion = SesionDB(
        usuario_id=usuario_id,
        token_hash=_hash_token(token),
        expira_en=datetime.now(timezone.utc) + timedelta(hours=DURACION_SESION_HORAS),
    )
    db.add(sesion)
    db.commit()
    return token


def _extraer_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="SesiÃ³n no vÃ¡lida")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="SesiÃ³n no vÃ¡lida")
    return token


def obtener_usuario_actual(
    request: Request,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> UsuarioDB:
    token = request.cookies.get(COOKIE_SESION)
    if not token:
        # Compatibilidad temporal con clientes que aÃºn envÃ­an Bearer.
        token = _extraer_bearer(authorization)
    token_hash = _hash_token(token)
    sesion = db.scalar(
        select(SesionDB).where(
            SesionDB.token_hash == token_hash,
            SesionDB.expira_en > datetime.now(timezone.utc),
        )
    )
    if sesion is None:
        raise HTTPException(status_code=401, detail="SesiÃ³n no vÃ¡lida")

    usuario = db.get(UsuarioDB, sesion.usuario_id)
    if usuario is None:
        raise HTTPException(status_code=401, detail="SesiÃ³n no vÃ¡lida")
    return usuario


def requerir_admin(usuario: UsuarioDB = Depends(obtener_usuario_actual)) -> UsuarioDB:
    if not usuario.es_admin:
        raise HTTPException(status_code=403, detail="No tenÃ©s permisos de administrador")
    return usuario


def _a_publico(usuario: UsuarioDB) -> Usuario:
    return Usuario(
        id=usuario.id,
        nombre=usuario.nombre,
        email=usuario.email,
        telefono=usuario.telefono,
        es_admin=usuario.es_admin,
    )


def _a_producto(producto: ProductoDB) -> Producto:
    return Producto(
        id=producto.id,
        title=producto.title,
        price=float(producto.price),
        description=producto.description,
        category=producto.category,
        image=producto.image,
        rating={"rate": producto.rating_rate, "count": producto.rating_count},
        en_oferta=producto.en_oferta,
        precio_oferta=float(producto.precio_oferta) if producto.precio_oferta is not None else None,
    )


@app.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(select(1))
    return {"status": "ok"}


@app.get("/api/sesion/actual", response_model=Usuario)
def sesion_actual(
    response: Response,
    usuario: UsuarioDB = Depends(obtener_usuario_actual),
) -> Usuario:
    response.headers["Cache-Control"] = "no-store"
    return _a_publico(usuario)


@app.get("/api/productos", response_model=list[Producto])
def listar_productos(
    response: Response, db: Session = Depends(get_db)
) -> list[Producto]:
    productos = db.scalars(
        select(ProductoDB).where(ProductoDB.activo.is_(True)).order_by(ProductoDB.id)
    ).all()
    response.headers["Cache-Control"] = "public, max-age=60"
    return [_a_producto(producto) for producto in productos]


@app.post("/api/productos", response_model=Producto, status_code=201)
@limiter.limit(LIMITE_ADMIN)
def crear_producto(
    request: Request,
    datos: ProductoCrear,
    db: Session = Depends(get_db),
    admin: UsuarioDB = Depends(requerir_admin),
) -> Producto:
    # El id lo asigna la secuencia de PostgreSQL: evita colisiones entre altas simultÃ¡neas.
    producto = ProductoDB(
        title=datos.title.strip(),
        price=datos.price,
        description=datos.description.strip(),
        category=datos.category.strip(),
        image=datos.image,
        rating_rate=datos.rating.rate,
        rating_count=datos.rating.count,
        en_oferta=datos.en_oferta,
        precio_oferta=datos.precio_oferta,
        activo=True,
    )
    db.add(producto)
    db.flush()
    db.add(
        AuditoriaAdminDB(
            usuario_id=admin.id, accion="crear", producto_id=producto.id
        )
    )
    db.commit()
    db.refresh(producto)
    return _a_producto(producto)


@app.delete("/api/productos/{producto_id}", status_code=204)
@limiter.limit(LIMITE_ADMIN)
def eliminar_producto(
    producto_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: UsuarioDB = Depends(requerir_admin),
) -> Response:
    producto = db.get(ProductoDB, producto_id)
    if producto is None or not producto.activo:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    producto.activo = False
    db.add(
        AuditoriaAdminDB(
            usuario_id=admin.id, accion="eliminar", producto_id=producto.id
        )
    )
    db.commit()
    return Response(status_code=204)


@app.get("/api/registro/estado")
@limiter.limit(LIMITE_REGISTRO)
def estado_registro(request: Request, db: Session = Depends(get_db)) -> Response:
    primer_usuario = AUTO_ADMIN_PRIMER_USUARIO and (
        db.scalar(select(func.count()).select_from(UsuarioDB)) == 0
    )
    return Response(
        content='{"primer_usuario": %s}' % ("true" if primer_usuario else "false"),
        media_type="application/json",
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/usuarios", response_model=SesionIniciada, status_code=201)
@limiter.limit(LIMITE_REGISTRO)
def registrar_usuario(
    request: Request,
    response: Response,
    datos: UsuarioCrear,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> SesionIniciada:
    email = datos.email.lower().strip()

    if db.scalar(select(UsuarioDB).where(UsuarioDB.email == email)) is not None:
        raise HTTPException(status_code=409, detail="Ese email ya est? registrado")

    if AUTO_ADMIN_PRIMER_USUARIO:
        # Serializa la decisi??n de "primer usuario" para evitar dos admins en registros simult?neos.
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": BLOQUEO_PRIMER_USUARIO})
        es_admin = db.scalar(select(func.count()).select_from(UsuarioDB)) == 0
    else:
        es_admin = False

    usuario = UsuarioDB(
        nombre=datos.nombre.strip(),
        email=email,
        telefono=datos.telefono.strip(),
        password_hash=_crear_hash(datos.password),
        es_admin=es_admin,
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Protecci??n ante carrera: dos registros simult?neos con el mismo email.
        raise HTTPException(status_code=409, detail="Ese email ya est? registrado")
    db.refresh(usuario)

    token = _crear_sesion(db, usuario.id)
    _establecer_cookie_sesion(response, token)
    background_tasks.add_task(
        enviar_email_bienvenida, usuario.email, usuario.nombre, usuario.es_admin
    )
    return SesionIniciada(usuario=_a_publico(usuario))


@app.post("/api/ingresar", response_model=SesionIniciada)
@limiter.limit(LIMITE_INGRESO)
def ingresar(
    request: Request,
    response: Response,
    datos: UsuarioIngreso,
    db: Session = Depends(get_db),
) -> SesionIniciada:
    email = datos.email.lower().strip()
    usuario = db.scalar(select(UsuarioDB).where(UsuarioDB.email == email))

    if usuario is None or not _verificar_hash(
        datos.password, usuario.password_hash
    ):
        raise HTTPException(status_code=401, detail="Credenciales invÃ¡lidas")

    token = _crear_sesion(db, usuario.id)
    _establecer_cookie_sesion(response, token)
    return SesionIniciada(usuario=_a_publico(usuario))


@app.post("/api/salir", status_code=204)
def salir(
    request: Request,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Response:
    token = request.cookies.get(COOKIE_SESION)
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()

    if token:
        sesion = db.scalar(
            select(SesionDB).where(SesionDB.token_hash == _hash_token(token))
        )
        if sesion is not None:
            db.delete(sesion)
            db.commit()

    respuesta = Response(status_code=204)
    respuesta.delete_cookie(
        COOKIE_SESION,
        path=RUTA_COOKIE,
        secure=not ES_DESARROLLO,
        samesite="strict",
    )
    return respuesta


@app.post("/api/salir/todas", status_code=204)
def salir_todas(
    db: Session = Depends(get_db),
    usuario: UsuarioDB = Depends(obtener_usuario_actual),
) -> Response:
    db.execute(delete(SesionDB).where(SesionDB.usuario_id == usuario.id))
    db.commit()

    respuesta = Response(status_code=204)
    respuesta.delete_cookie(
        COOKIE_SESION,
        path=RUTA_COOKIE,
        secure=not ES_DESARROLLO,
        samesite="strict",
    )
    return respuesta

