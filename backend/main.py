import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Body, BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from db_models import (
    AuditoriaAdminDB,
    PedidoDB,
    PedidoDetalleDB,
    ProductoDB,
    SesionDB,
    UsuarioDB,
)
from mailer import enviar_email_bienvenida
from models import (
    PedidoCreado,
    PedidoCrear,
    PedidoDetalleVista,
    PedidoEstadoActualizar,
    PedidoVista,
    Producto,
    ProductoActualizar,
    ProductoCrear,
    SesionIniciada,
    StockActualizar,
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

ORIGENES_PERMITIDOS = [
    origen.strip().rstrip("/")
    for origen in (
        _origenes_configurados.split(",") if _origenes_configurados else _ORIGENES_DEV
    )
    if origen.strip()
]

if ES_PRODUCCION and any(
    "localhost" in origen or "127.0.0.1" in origen
    for origen in ORIGENES_PERMITIDOS
):
    raise RuntimeError("ALLOWED_ORIGINS no puede incluir orígenes de desarrollo en producción")

LIMITE_INGRESO = os.getenv("RATE_LIMIT_INGRESO", "10/minute")
LIMITE_REGISTRO = os.getenv("RATE_LIMIT_REGISTRO", "5/minute")
LIMITE_ADMIN = os.getenv("RATE_LIMIT_ADMIN", "30/minute")
LIMITE_PEDIDO = os.getenv("RATE_LIMIT_PEDIDO", "20/minute")
DURACION_SESION_HORAS = int(os.getenv("SESSION_HOURS", "72"))
AUTO_ADMIN_PRIMER_USUARIO = os.getenv("AUTO_ADMIN_PRIMER_USUARIO", "true").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
BLOQUEO_PRIMER_USUARIO = 861001
PEDIDO_EXPIRA_HORAS = int(os.getenv("PEDIDO_EXPIRA_HORAS", "24"))

COOKIE_SESION = "vineria_sesion"
RUTA_COOKIE = "/api"
WHATSAPP_NUMERO = "".join(c for c in os.getenv("WHATSAPP_NUMERO", "") if c.isdigit())


def _clave_rate_limit(request: Request) -> str:
    # Uvicorn reescribe client.host desde X-Forwarded-For solo si el proxy es de confianza
    # (--proxy-headers --forwarded-allow-ips 127.0.0.1). No leer el header directamente:
    # un cliente que llegue al puerto 8000 podría falsificarlo para evadir el límite.
    if request.client and request.client.host:
        return request.client.host
    return "desconocido"


limiter = Limiter(key_func=_clave_rate_limit)
app = FastAPI(title="Vinería API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES_PERMITIDOS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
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
            if origen.rstrip("/") not in ORIGENES_PERMITIDOS:
                return JSONResponse(
                    status_code=403, content={"detail": "Origen no permitido"}
                )
        else:
            sitio = request.headers.get("sec-fetch-site")
            if sitio not in {"same-origin", "none"}:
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
    try:
        salt_hex, digest_hex = almacenado.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        digest = bytes.fromhex(digest_hex)
    except (AttributeError, TypeError, ValueError):
        return False
    calculado = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _ITERACIONES_HASH,
    )
    return secrets.compare_digest(calculado, digest)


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


def obtener_usuario_actual(
    request: Request,
    db: Session = Depends(get_db),
) -> UsuarioDB:
    token = request.cookies.get(COOKIE_SESION)
    if not token:
        raise HTTPException(status_code=401, detail="Sesión no válida")
    token_hash = _hash_token(token)
    sesion = db.scalar(
        select(SesionDB).where(
            SesionDB.token_hash == token_hash,
            SesionDB.expira_en > datetime.now(timezone.utc),
        )
    )
    if sesion is None:
        raise HTTPException(status_code=401, detail="Sesión no válida")

    usuario = db.get(UsuarioDB, sesion.usuario_id)
    if usuario is None:
        raise HTTPException(status_code=401, detail="Sesión no válida")
    return usuario


def requerir_admin(usuario: UsuarioDB = Depends(obtener_usuario_actual)) -> UsuarioDB:
    if not usuario.es_admin:
        raise HTTPException(status_code=403, detail="No tenés permisos de administrador")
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
        stock=producto.stock,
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
    response.headers["Cache-Control"] = "no-store"
    return [_a_producto(producto) for producto in productos]


@app.post("/api/productos", response_model=Producto, status_code=201)
@limiter.limit(LIMITE_ADMIN)
def crear_producto(
    request: Request,
    datos: ProductoCrear,
    db: Session = Depends(get_db),
    admin: UsuarioDB = Depends(requerir_admin),
) -> Producto:
    # El id lo asigna la secuencia de PostgreSQL: evita colisiones entre altas simultáneas.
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
        stock=datos.stock,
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


@app.patch("/api/productos/{producto_id}", response_model=Producto)
@limiter.limit(LIMITE_ADMIN)
def editar_producto(
    producto_id: int,
    request: Request,
    datos: ProductoActualizar,
    db: Session = Depends(get_db),
    admin: UsuarioDB = Depends(requerir_admin),
) -> Producto:
    sentencia = select(ProductoDB).where(
        ProductoDB.id == producto_id, ProductoDB.activo.is_(True)
    )
    if datos.stock_esperado is not None:
        sentencia = sentencia.with_for_update()
    producto = db.scalar(sentencia)
    if producto is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    if datos.stock_esperado is not None and producto.stock != datos.stock_esperado:
        raise HTTPException(
            status_code=409,
            detail=(
                f"El stock cambió (actual: {producto.stock}); "
                "recargá el producto e intentá nuevamente"
            ),
        )

    nuevo_price = datos.price if datos.price is not None else float(producto.price)
    nuevo_en_oferta = (
        datos.en_oferta if datos.en_oferta is not None else producto.en_oferta
    )
    if "precio_oferta" in datos.model_fields_set:
        nuevo_precio_oferta = datos.precio_oferta
    else:
        nuevo_precio_oferta = (
            float(producto.precio_oferta)
            if producto.precio_oferta is not None
            else None
        )

    if datos.precio_oferta is not None and not nuevo_en_oferta:
        raise HTTPException(
            status_code=422, detail="precio_oferta requiere en_oferta=true"
        )

    if not nuevo_en_oferta:
        nuevo_precio_oferta = None
    elif nuevo_precio_oferta is None:
        raise HTTPException(
            status_code=422,
            detail="precio_oferta es obligatorio para un producto en oferta",
        )
    elif nuevo_precio_oferta >= nuevo_price:
        raise HTTPException(
            status_code=422, detail="precio_oferta debe ser menor que price"
        )

    if datos.title is not None:
        producto.title = datos.title
    if datos.description is not None:
        producto.description = datos.description
    if datos.category is not None:
        producto.category = datos.category
    if datos.image is not None:
        producto.image = datos.image
    if datos.rating is not None:
        producto.rating_rate = datos.rating.rate
        producto.rating_count = datos.rating.count
    if datos.stock is not None:
        producto.stock = datos.stock
    producto.price = nuevo_price
    producto.en_oferta = nuevo_en_oferta
    producto.precio_oferta = nuevo_precio_oferta

    db.add(
        AuditoriaAdminDB(
            usuario_id=admin.id, accion="editar_producto", producto_id=producto.id
        )
    )
    db.commit()
    db.refresh(producto)
    return _a_producto(producto)


@app.patch("/api/productos/{producto_id}/stock", response_model=Producto)
@limiter.limit(LIMITE_ADMIN)
def actualizar_stock(
    producto_id: int,
    request: Request,
    datos: StockActualizar,
    db: Session = Depends(get_db),
    admin: UsuarioDB = Depends(requerir_admin),
) -> Producto:
    sentencia = select(ProductoDB).where(
        ProductoDB.id == producto_id, ProductoDB.activo.is_(True)
    )
    if datos.stock_esperado is not None:
        sentencia = sentencia.with_for_update()
    producto = db.scalar(sentencia)
    if producto is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    if datos.stock_esperado is not None and producto.stock != datos.stock_esperado:
        raise HTTPException(
            status_code=409,
            detail=(
                f"El stock cambió (actual: {producto.stock}); "
                "recargá el producto e intentá nuevamente"
            ),
        )

    producto.stock = datos.stock
    db.add(
        AuditoriaAdminDB(
            usuario_id=admin.id, accion="editar_stock", producto_id=producto.id
        )
    )
    db.commit()
    db.refresh(producto)
    return _a_producto(producto)


@app.get("/api/config/whatsapp")
def configuracion_whatsapp(response: Response) -> dict[str, str | None]:
    response.headers["Cache-Control"] = "no-store"
    if len(WHATSAPP_NUMERO) < 8 or len(WHATSAPP_NUMERO) > 15:
        return {"numero": None}
    return {"numero": WHATSAPP_NUMERO}


def _restaurar_stock_pedido(db: Session, pedido_id: int) -> None:
    detalles = db.scalars(
        select(PedidoDetalleDB).where(PedidoDetalleDB.pedido_id == pedido_id)
    ).all()
    for detalle in sorted(detalles, key=lambda item: item.producto_id):
        db.execute(
            update(ProductoDB)
            .where(ProductoDB.id == detalle.producto_id)
            .values(stock=ProductoDB.stock + detalle.cantidad)
        )


def _expirar_pedidos_pendientes(db: Session) -> None:
    """Cierra pedidos pendientes sin confirmar y devuelve el stock reservado."""
    if PEDIDO_EXPIRA_HORAS <= 0:
        return
    corte = datetime.now(timezone.utc) - timedelta(hours=PEDIDO_EXPIRA_HORAS)
    pedidos = db.scalars(
        select(PedidoDB)
        .where(PedidoDB.estado == "pendiente", PedidoDB.creado_en < corte)
        .with_for_update(skip_locked=True)
    ).all()
    if not pedidos:
        return

    for pedido in pedidos:
        _restaurar_stock_pedido(db, pedido.id)
        pedido.estado = "expirado"
        db.add(
            AuditoriaAdminDB(
                usuario_id=None, accion="expirar_pedido", pedido_id=pedido.id
            )
        )
    db.commit()


def _a_pedido(db: Session, pedido: PedidoDB) -> PedidoVista:
    detalles = db.scalars(
        select(PedidoDetalleDB).where(PedidoDetalleDB.pedido_id == pedido.id)
    ).all()
    titulos = (
        {
            producto.id: producto.title
            for producto in db.scalars(
                select(ProductoDB).where(
                    ProductoDB.id.in_([detalle.producto_id for detalle in detalles])
                )
            ).all()
        }
        if detalles
        else {}
    )
    return PedidoVista(
        id=pedido.id,
        codigo=pedido.codigo,
        creado_en=pedido.creado_en,
        total=float(pedido.total),
        estado=pedido.estado,
        whatsapp_texto=pedido.whatsapp_texto,
        items=[
            PedidoDetalleVista(
                producto_id=detalle.producto_id,
                titulo=titulos.get(detalle.producto_id, f"Producto #{detalle.producto_id}"),
                cantidad=detalle.cantidad,
                precio_unitario=float(detalle.precio_unitario),
                subtotal=float(detalle.subtotal),
            )
            for detalle in detalles
        ],
    )


@app.get("/api/pedidos", response_model=list[PedidoVista])
@limiter.limit(LIMITE_ADMIN)
def listar_pedidos(
    request: Request,
    db: Session = Depends(get_db),
    admin: UsuarioDB = Depends(requerir_admin),
) -> list[PedidoVista]:
    _expirar_pedidos_pendientes(db)
    pedidos = db.scalars(
        select(PedidoDB)
        .order_by(PedidoDB.creado_en.desc(), PedidoDB.id.desc())
        .limit(100)
    ).all()
    return [_a_pedido(db, pedido) for pedido in pedidos]


@app.patch("/api/pedidos/{pedido_id}", response_model=PedidoVista)
@limiter.limit(LIMITE_ADMIN)
def cambiar_estado_pedido(
    pedido_id: int,
    request: Request,
    datos: PedidoEstadoActualizar,
    db: Session = Depends(get_db),
    admin: UsuarioDB = Depends(requerir_admin),
) -> PedidoVista:
    _expirar_pedidos_pendientes(db)
    pedido = db.get(PedidoDB, pedido_id)
    if pedido is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    if pedido.estado != "pendiente":
        raise HTTPException(status_code=409, detail="El pedido ya fue gestionado")

    resultado = db.execute(
        update(PedidoDB)
        .where(PedidoDB.id == pedido_id, PedidoDB.estado == "pendiente")
        .values(estado=datos.estado)
    )
    if resultado.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="El pedido ya fue gestionado")

    if datos.estado == "cancelado":
        _restaurar_stock_pedido(db, pedido_id)

    db.add(
        AuditoriaAdminDB(
            usuario_id=admin.id,
            accion="cancelar_pedido" if datos.estado == "cancelado" else "confirmar_pedido",
            pedido_id=pedido_id,
        )
    )
    db.commit()
    db.refresh(pedido)
    return _a_pedido(db, pedido)


@app.post("/api/pedidos", response_model=PedidoCreado, status_code=201)
@limiter.limit(LIMITE_PEDIDO)
def crear_pedido(
    request: Request,
    datos: PedidoCrear = Body(...),
    db: Session = Depends(get_db),
) -> PedidoCreado:
    _expirar_pedidos_pendientes(db)
    if len(WHATSAPP_NUMERO) < 8 or len(WHATSAPP_NUMERO) > 15:
        raise HTTPException(
            status_code=503, detail="WhatsApp no está configurado en la tienda"
        )

    ids = [item.producto_id for item in datos.items]
    productos = {
        producto.id: producto
        for producto in db.scalars(
            select(ProductoDB).where(
                ProductoDB.id.in_(ids), ProductoDB.activo.is_(True)
            )
        ).all()
    }
    if len(productos) != len(ids):
        raise HTTPException(
            status_code=404, detail="Uno o más productos ya no están disponibles"
        )

    for item in datos.items:
        producto = productos[item.producto_id]
        if producto.stock < item.cantidad:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Stock insuficiente para {producto.title}: "
                    f"disponible {producto.stock}, solicitado {item.cantidad}"
                ),
            )

    # Orden fijo de bloqueo de filas: evita deadlocks entre pedidos simultáneos.
    for item in sorted(datos.items, key=lambda linea: linea.producto_id):
        resultado = db.execute(
            update(ProductoDB)
            .where(
                ProductoDB.id == item.producto_id,
                ProductoDB.activo.is_(True),
                ProductoDB.stock >= item.cantidad,
            )
            .values(stock=ProductoDB.stock - item.cantidad)
        )
        if resultado.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Stock insuficiente para {productos[item.producto_id].title}; "
                    "intentá nuevamente"
                ),
            )

    detalles = []
    lineas = ["Hola, quisiera hacer este pedido:"]
    total = 0.0
    for item in datos.items:
        producto = productos[item.producto_id]
        precio = (
            producto.precio_oferta
            if producto.en_oferta and producto.precio_oferta is not None
            else producto.price
        )
        subtotal = round(float(precio) * item.cantidad, 2)
        total += subtotal
        lineas.append(f"• {item.cantidad} x {producto.title} — {subtotal:,.2f}")
        detalles.append(
            {
                "producto_id": producto.id,
                "cantidad": item.cantidad,
                "precio_unitario": float(precio),
                "subtotal": subtotal,
                "titulo": producto.title,
            }
        )

    total = round(total, 2)
    lineas.append(f"Total: {total:,.2f}")
    if datos.nombre:
        lineas.append(f"Nombre: {datos.nombre}")
    texto = "\n".join(lineas)

    codigo = secrets.token_hex(4).upper()
    while db.scalar(select(PedidoDB).where(PedidoDB.codigo == codigo)) is not None:
        codigo = secrets.token_hex(4).upper()

    # El código va primero: el enlace de WhatsApp recorta mensajes largos y no
    # debe perder la referencia del pedido.
    mensaje = f"Código de pedido: {codigo}\n{texto}"
    pedido = PedidoDB(
        codigo=codigo,
        total=total,
        estado="pendiente",
        whatsapp_texto=mensaje,
    )
    db.add(pedido)
    db.flush()
    for detalle in detalles:
        db.add(
            PedidoDetalleDB(
                pedido_id=pedido.id,
                producto_id=detalle["producto_id"],
                cantidad=detalle["cantidad"],
                precio_unitario=detalle["precio_unitario"],
                subtotal=detalle["subtotal"],
            )
        )
    db.commit()

    return PedidoCreado(
        codigo=codigo,
        whatsapp_texto=mensaje,
        total=total,
        items=detalles,
    )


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
        raise HTTPException(status_code=409, detail="Ese email ya está registrado")

    if AUTO_ADMIN_PRIMER_USUARIO:
        # Serializa la decisión de "primer usuario" para evitar dos admins en registros simultáneos.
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
        # Protección ante carrera: dos registros simultáneos con el mismo email.
        raise HTTPException(status_code=409, detail="Ese email ya está registrado")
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
        raise HTTPException(status_code=401, detail="Credenciales inválidas")

    token = _crear_sesion(db, usuario.id)
    _establecer_cookie_sesion(response, token)
    return SesionIniciada(usuario=_a_publico(usuario))


@app.post("/api/salir", status_code=204)
def salir(
    request: Request,
    db: Session = Depends(get_db),
) -> Response:
    token = request.cookies.get(COOKIE_SESION)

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

