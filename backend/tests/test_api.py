from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import select

import main
from conftest import CABECERA_MISMO_ORIGEN, iniciar_sesion
from db_models import AuditoriaAdminDB, PedidoDB, PedidoDetalleDB, ProductoDB
from mailer import enviar_email_bienvenida
from models import PedidoCrear, ProductoCrear, UsuarioCrear


def test_health_y_productos_publicos(client, producto):
    assert client.get("/health").json() == {"status": "ok"}

    respuesta = client.get("/api/productos")
    assert respuesta.status_code == 200
    assert respuesta.headers["cache-control"] == "no-store"
    assert len(respuesta.json()) == 1
    assert respuesta.json()[0]["stock"] == 5


def test_editar_producto_persiste_en_bd(client, db_session, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    respuesta = client.patch(
        f"/api/productos/{producto.id}",
        json={"price": 1500, "stock": 9, "stock_esperado": 5, "precio_oferta": None},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["price"] == 1500
    assert cuerpo["stock"] == 9

    # Se consulta la fila real en una sesión nueva para confirmar el commit.
    db_session.expire_all()
    fila = db_session.get(ProductoDB, producto.id)
    assert float(fila.price) == 1500
    assert fila.stock == 9
    assert fila.precio_oferta is None

    listado = client.get("/api/productos").json()
    assert listado[0]["price"] == 1500
    assert listado[0]["stock"] == 9

    auditoria = db_session.scalars(
        select(AuditoriaAdminDB).where(
            AuditoriaAdminDB.accion == "editar_producto",
            AuditoriaAdminDB.producto_id == producto.id,
        )
    ).all()
    assert len(auditoria) == 1
    assert auditoria[0].usuario_id == admin.id


def test_editar_producto_en_oferta_valida_y_persiste(client, db_session, admin, producto):
    producto.en_oferta = True
    producto.precio_oferta = 800
    db_session.commit()

    iniciar_sesion(client, admin.email, "Admin123")
    # Una edición parcial conserva el precio de oferta existente.
    parcial = client.patch(
        f"/api/productos/{producto.id}",
        json={"title": "Malbec Reserva"},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert parcial.status_code == 200, parcial.text
    assert parcial.json()["precio_oferta"] == 800

    precio_bajo = client.patch(
        f"/api/productos/{producto.id}",
        json={"price": 700},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert precio_bajo.status_code == 422

    oferta_mayor = client.patch(
        f"/api/productos/{producto.id}",
        json={"price": 1000, "stock": 3, "precio_oferta": 1200},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert oferta_mayor.status_code == 422

    oferta_sin_flag = client.patch(
        f"/api/productos/{producto.id}",
        json={"en_oferta": False, "precio_oferta": 900},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert oferta_sin_flag.status_code == 422

    db_session.expire_all()
    fila = db_session.get(ProductoDB, producto.id)
    assert float(fila.price) == 1000
    assert float(fila.precio_oferta) == 800
    assert fila.stock == 5

    valido = client.patch(
        f"/api/productos/{producto.id}",
        json={"price": 1200, "stock": 3, "precio_oferta": 900},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert valido.status_code == 200

    db_session.expire_all()
    fila = db_session.get(ProductoDB, producto.id)
    assert float(fila.price) == 1200
    assert float(fila.precio_oferta) == 900
    assert fila.stock == 3


def test_editar_producto_todos_los_campos_persiste(client, db_session, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    respuesta = client.patch(
        f"/api/productos/{producto.id}",
        json={
            "title": "Malbec Gran Reserva",
            "description": "Cosecha 2022",
            "category": "Vinos",
            "image": "/imagenes/malbec-gran-reserva.webp",
            "rating": {"rate": 4.5, "count": 12},
            "price": 2500,
            "stock": 7,
            "stock_esperado": 5,
            "en_oferta": True,
            "precio_oferta": 1900,
        },
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 200, respuesta.text
    vista = respuesta.json()
    assert vista["title"] == "Malbec Gran Reserva"
    assert vista["rating"] == {"rate": 4.5, "count": 12}
    assert vista["en_oferta"] is True

    db_session.expire_all()
    fila = db_session.get(ProductoDB, producto.id)
    assert fila.title == "Malbec Gran Reserva"
    assert fila.description == "Cosecha 2022"
    assert fila.image == "/imagenes/malbec-gran-reserva.webp"
    assert fila.rating_rate == 4.5
    assert fila.rating_count == 12
    assert fila.en_oferta is True
    assert float(fila.precio_oferta) == 1900
    assert fila.stock == 7

    assert client.get("/api/productos").json()[0]["title"] == "Malbec Gran Reserva"


def test_editar_producto_rechaza_imagen_invalida(client, db_session, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    respuesta = client.patch(
        f"/api/productos/{producto.id}",
        json={"image": "/imagenes/../secreto.webp"},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 422
    db_session.expire_all()
    assert db_session.get(ProductoDB, producto.id).image == "/imagenes/malbec.webp"


def test_editar_producto_precio_oferta_requiere_en_oferta(
    client, db_session, admin, producto
):
    iniciar_sesion(client, admin.email, "Admin123")
    respuesta = client.patch(
        f"/api/productos/{producto.id}",
        json={"precio_oferta": 800},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 422
    db_session.expire_all()
    assert db_session.get(ProductoDB, producto.id).precio_oferta is None


def test_editar_producto_desactiva_oferta_limpia_precio(
    client, db_session, admin, producto
):
    producto.en_oferta = True
    producto.precio_oferta = 800
    db_session.commit()
    iniciar_sesion(client, admin.email, "Admin123")

    respuesta = client.patch(
        f"/api/productos/{producto.id}",
        json={"en_oferta": False},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["precio_oferta"] is None
    db_session.expire_all()
    fila = db_session.get(ProductoDB, producto.id)
    assert fila.en_oferta is False
    assert fila.precio_oferta is None


def test_editar_producto_stock_esperado_conflicto(client, db_session, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    # Un pedido modifica el stock mientras el admin tenía abierto el formulario.
    pedido = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 2}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert pedido.status_code == 201

    conflicto = client.patch(
        f"/api/productos/{producto.id}",
        json={"price": 1500, "stock": 10, "stock_esperado": 5},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert conflicto.status_code == 409
    assert "actual: 3" in conflicto.json()["detail"]

    db_session.expire_all()
    fila = db_session.get(ProductoDB, producto.id)
    assert float(fila.price) == 1000
    assert fila.stock == 3

    guardado = client.patch(
        f"/api/productos/{producto.id}",
        json={"price": 1500, "stock": 10, "stock_esperado": 3},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert guardado.status_code == 200
    db_session.expire_all()
    assert db_session.get(ProductoDB, producto.id).stock == 10


def test_actualizar_stock_con_esperado(client, db_session, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    conflicto = client.patch(
        f"/api/productos/{producto.id}/stock",
        json={"stock": 8, "stock_esperado": 4},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert conflicto.status_code == 409

    valido = client.patch(
        f"/api/productos/{producto.id}/stock",
        json={"stock": 8, "stock_esperado": 5},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert valido.status_code == 200
    db_session.expire_all()
    assert db_session.get(ProductoDB, producto.id).stock == 8


def test_editar_producto_requiere_admin(client, db_session, usuario_normal, producto):
    iniciar_sesion(client, usuario_normal.email, "Cliente123")
    respuesta = client.patch(
        f"/api/productos/{producto.id}",
        json={"price": 1500, "stock": 9, "precio_oferta": None},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 403
    db_session.expire_all()
    assert float(db_session.get(ProductoDB, producto.id).price) == 1000


def test_editar_producto_inexistente_devuelve_404(client, admin):
    iniciar_sesion(client, admin.email, "Admin123")
    respuesta = client.patch(
        "/api/productos/9999",
        json={"price": 1500, "stock": 9, "precio_oferta": None},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 404


def test_crear_pedido_descuenta_stock(client, producto):
    respuesta = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 2}], "nombre": "Ana"},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["total"] == 2000
    assert "Código de pedido:" in cuerpo["whatsapp_texto"]
    assert "Nombre: Ana" in cuerpo["whatsapp_texto"]

    assert client.get("/api/productos").json()[0]["stock"] == 3


def test_crear_pedido_sin_stock_devuelve_409(client, producto):
    respuesta = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 6}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert respuesta.status_code == 409
    assert client.get("/api/productos").json()[0]["stock"] == 5


def test_pedidos_requieren_admin_y_csrf(client, admin, producto):
    assert client.get("/api/pedidos").status_code == 401

    iniciar_sesion(client, admin.email, "Admin123")
    sin_cabeceras = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 1}]},
    )
    assert sin_cabeceras.status_code == 403

    origen_invalido = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 1}]},
        headers={"Origin": "https://otro-sitio.example"},
    )
    assert origen_invalido.status_code == 403


def test_cancelar_pedido_devuelve_stock_y_no_se_repite(client, db_session, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    creado = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 3}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert creado.status_code == 201
    assert client.get("/api/productos").json()[0]["stock"] == 2

    listado = client.get("/api/pedidos")
    assert listado.status_code == 200
    pedido = listado.json()[0]
    assert pedido["estado"] == "pendiente"
    assert pedido["items"][0]["titulo"] == "Malbec"

    cancelado = client.patch(
        f"/api/pedidos/{pedido['id']}",
        json={"estado": "cancelado"},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert cancelado.status_code == 200
    assert cancelado.json()["estado"] == "cancelado"
    assert client.get("/api/productos").json()[0]["stock"] == 5

    repeticion = client.patch(
        f"/api/pedidos/{pedido['id']}",
        json={"estado": "cancelado"},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert repeticion.status_code == 409
    assert client.get("/api/productos").json()[0]["stock"] == 5


def test_confirmar_pedido_no_modifica_stock(client, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 2}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    pedido = client.get("/api/pedidos").json()[0]

    confirmado = client.patch(
        f"/api/pedidos/{pedido['id']}",
        json={"estado": "confirmado"},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert confirmado.status_code == 200
    assert client.get("/api/productos").json()[0]["stock"] == 3


def test_expirar_pedido_pendiente_devuelve_stock(client, db_session, admin, producto):
    vencido = PedidoDB(
        codigo="VENCIDO1",
        total=1000,
        estado="pendiente",
        whatsapp_texto="Pedido viejo",
        creado_en=datetime.now(timezone.utc) - timedelta(hours=30),
    )
    db_session.add(vencido)
    db_session.flush()
    db_session.add(
        PedidoDetalleDB(
            pedido_id=vencido.id,
            producto_id=producto.id,
            cantidad=2,
            precio_unitario=1000,
            subtotal=2000,
        )
    )
    db_session.commit()
    db_session.expire(producto, ["stock"])

    assert client.get("/api/productos").json()[0]["stock"] == 5
    iniciar_sesion(client, admin.email, "Admin123")

    pedidos = client.get("/api/pedidos").json()
    assert len(pedidos) == 1
    assert pedidos[0]["estado"] == "expirado"
    assert client.get("/api/productos").json()[0]["stock"] == 7


def test_autenticacion_cookie_sin_bearer(client, db_session, admin):
    token = main._crear_sesion(db_session, admin.id)
    # La cookie es la única credencial admitida.
    assert (
        client.get(
            "/api/sesion/actual", headers={"Authorization": f"Bearer {token}"}
        ).status_code
        == 401
    )
    iniciar_sesion(client, admin.email, "Admin123")
    assert client.get("/api/sesion/actual").json()["es_admin"] is True

    salida = client.post("/api/salir", headers=CABECERA_MISMO_ORIGEN)
    assert salida.status_code == 204
    assert client.get("/api/sesion/actual").status_code == 401


def test_hash_malformado_no_falla():
    assert main._verificar_hash("Admin123", "no-es-un-hash") is False


def test_validaciones_de_entrada():
    with pytest.raises(ValidationError):
        ProductoCrear(
            title="Vino",
            price=100,
            description="Desc",
            category="Vinos",
            image="/imagenes/../secreto.webp",
            stock=1,
        )
    with pytest.raises(ValidationError):
        ProductoCrear(
            title="Vino",
            price=100,
            description="Desc",
            category="Vinos",
            image="/imagenes/vino.webp",
            en_oferta=True,
            precio_oferta=100,
            stock=1,
        )
    with pytest.raises(ValidationError):
        UsuarioCrear(
            nombre="Ana",
            email="ana@example.com",
            telefono="+541123456789",
            password="sinMayuscula1",
        )
    with pytest.raises(ValidationError):
        PedidoCrear(
            items=[
                {"producto_id": 1, "cantidad": 1},
                {"producto_id": 1, "cantidad": 2},
            ]
        )


def test_mailer_escapa_html(monkeypatch):
    mensajes = []

    class SMTPFalso:
        def __init__(self, host, port, timeout=15):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            pass

        def starttls(self):
            pass

        def login(self, user, password):
            pass

        def send_message(self, mensaje):
            mensajes.append(mensaje)

    monkeypatch.setattr("mailer.smtplib.SMTP", SMTPFalso)
    monkeypatch.setenv("EMAIL_NOTIFICACIONES", "true")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_USER", "hola@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "secreto")
    monkeypatch.setenv("SMTP_FROM", "Vinería <hola@example.com>")

    enviar_email_bienvenida("ana@example.com", "<script>alert(1)</script>", False)
    assert len(mensajes) == 1
    html = mensajes[0].get_body(preferencelist=("html",)).get_content()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def _crear_pedido_vencido(db_session, producto, codigo="VENCIDO2", cantidad=2):
    vencido = PedidoDB(
        codigo=codigo,
        total=1000 * cantidad,
        estado="pendiente",
        whatsapp_texto="Pedido viejo",
        creado_en=datetime.now(timezone.utc) - timedelta(hours=30),
    )
    db_session.add(vencido)
    db_session.flush()
    db_session.add(
        PedidoDetalleDB(
            pedido_id=vencido.id,
            producto_id=producto.id,
            cantidad=cantidad,
            precio_unitario=1000,
            subtotal=1000 * cantidad,
        )
    )
    db_session.commit()
    return vencido


def test_expiracion_antes_de_confirmar_devuelve_409_y_stock(
    client, db_session, admin, producto
):
    iniciar_sesion(client, admin.email, "Admin123")
    creado = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 2}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert creado.status_code == 201
    pedido_id = db_session.scalars(
        select(PedidoDB).where(PedidoDB.codigo == creado.json()["codigo"])
    ).one().id
    assert client.get("/api/productos").json()[0]["stock"] == 3

    fila = db_session.get(PedidoDB, pedido_id)
    fila.creado_en = datetime.now(timezone.utc) - timedelta(hours=30)
    db_session.commit()

    confirmar = client.patch(
        f"/api/pedidos/{pedido_id}",
        json={"estado": "confirmado"},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert confirmar.status_code == 409

    pedidos = client.get("/api/pedidos").json()
    assert pedidos[0]["estado"] == "expirado"
    assert client.get("/api/productos").json()[0]["stock"] == 5


def test_auditoria_registra_pedido_id(client, db_session, admin, producto):
    iniciar_sesion(client, admin.email, "Admin123")
    client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 1}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    confirmado = client.get("/api/pedidos").json()[0]
    assert confirmado["estado"] == "pendiente"

    assert (
        client.patch(
            f"/api/pedidos/{confirmado['id']}",
            json={"estado": "confirmado"},
            headers=CABECERA_MISMO_ORIGEN,
        ).status_code
        == 200
    )

    client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 1}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    cancelado = client.get("/api/pedidos").json()[0]
    assert (
        client.patch(
            f"/api/pedidos/{cancelado['id']}",
            json={"estado": "cancelado"},
            headers=CABECERA_MISMO_ORIGEN,
        ).status_code
        == 200
    )

    vencido = _crear_pedido_vencido(db_session, producto, codigo="VENCIDO3")
    assert client.get("/api/pedidos").status_code == 200

    registros = db_session.scalars(select(AuditoriaAdminDB)).all()
    por_accion = {registro.accion: registro for registro in registros}
    assert por_accion["confirmar_pedido"].pedido_id == confirmado["id"]
    assert por_accion["confirmar_pedido"].usuario_id == admin.id
    assert por_accion["cancelar_pedido"].pedido_id == cancelado["id"]
    assert por_accion["cancelar_pedido"].usuario_id == admin.id
    assert por_accion["expirar_pedido"].pedido_id == vencido.id
    assert por_accion["expirar_pedido"].usuario_id is None


def test_whatsapp_texto_empieza_con_codigo_de_pedido(client, db_session, producto):
    creado = client.post(
        "/api/pedidos",
        json={"items": [{"producto_id": producto.id, "cantidad": 2}]},
        headers=CABECERA_MISMO_ORIGEN,
    )
    assert creado.status_code == 201
    cuerpo = creado.json()
    assert cuerpo["whatsapp_texto"].startswith(
        f"Código de pedido: {cuerpo['codigo']}\n"
    )
    fila = db_session.scalars(
        select(PedidoDB).where(PedidoDB.codigo == cuerpo["codigo"])
    ).one()
    assert fila.whatsapp_texto == cuerpo["whatsapp_texto"]


def test_expirar_pedidos_vencidos_restaura_stock(monkeypatch, db_session, producto):
    import expirar_pedidos

    vencido = _crear_pedido_vencido(db_session, producto, codigo="VENCIDO4")
    reciente = PedidoDB(
        codigo="RECIENTE",
        total=1000,
        estado="pendiente",
        whatsapp_texto="Pedido actual",
    )
    db_session.add(reciente)
    db_session.flush()
    db_session.add(
        PedidoDetalleDB(
            pedido_id=reciente.id,
            producto_id=producto.id,
            cantidad=1,
            precio_unitario=1000,
            subtotal=1000,
        )
    )
    db_session.commit()

    monkeypatch.setattr(expirar_pedidos, "get_db", lambda: iter((db_session,)))
    expirar_pedidos.expirar_pedidos_vencidos()
    db_session.expire_all()

    assert db_session.get(PedidoDB, vencido.id).estado == "expirado"
    assert db_session.get(PedidoDB, reciente.id).estado == "pendiente"
    # Solo se devuelve el stock del vencido (5 + 2); el pedido reciente no se toca.
    assert db_session.get(ProductoDB, producto.id).stock == 7
    assert (
        db_session.scalars(
            select(AuditoriaAdminDB).where(
                AuditoriaAdminDB.accion == "expirar_pedido",
                AuditoriaAdminDB.pedido_id == vencido.id,
            )
        ).one()
        is not None
    )
