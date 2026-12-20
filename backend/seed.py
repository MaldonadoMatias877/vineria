from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert

from database import SessionLocal
from db_models import ProductoDB

PRODUCTOS = [
    {
        "id": 1,
        "title": "Vino Toro Tinto",
        "price": 2000,
        "description": "Vino toro tinto tetra Pack 1L",
        "category": "Vinos",
        "image": "/imagenes/vino-toro.webp",
        "rating": {"rate": 3.6, "count": 145},
        "en_oferta": False,
        "precio_oferta": None,
        "activo": True,
    },
    {
        "id": 2,
        "title": "Vino Latitud 33",
        "price": 1500,
        "description": "Vino Latitud 33, ideal para acompañar carnes rojas y pastas.",
        "category": "Vinos",
        "image": "/imagenes/vino-latitud-33.webp",
        "rating": {"rate": 4.2, "count": 98},
        "en_oferta": False,
        "precio_oferta": None,
        "activo": True,
    },
    {
        "id": 3,
        "title": "Viñas de Balbo",
        "price": 2500,
        "description": "Vino Viñas de Balbo, de cuerpo equilibrado y final persistente.",
        "category": "Vinos",
        "image": "/imagenes/vinas-de-balbo.webp",
        "rating": {"rate": 4.0, "count": 76},
        "en_oferta": False,
        "precio_oferta": None,
        "activo": True,
    },
    {
        "id": 4,
        "title": "Vino Callia",
        "price": 3200,
        "description": "Vino Callia, de perfil frutado y suave.",
        "category": "Vinos",
        "image": "/imagenes/callia.webp",
        "rating": {"rate": 4.1, "count": 50},
        "en_oferta": True,
        "precio_oferta": 2890,
        "activo": True,
    },
    {
        "id": 5,
        "title": "Vino Chacabuco",
        "price": 2800,
        "description": "Vino Chacabuco, equilibrado y fácil de beber.",
        "category": "Vinos",
        "image": "/imagenes/chacabuco.webp",
        "rating": {"rate": 4.0, "count": 42},
        "en_oferta": False,
        "precio_oferta": None,
        "activo": True,
    },
    {
        "id": 6,
        "title": "Cordero con Piel de Lobo",
        "price": 3500,
        "description": "Cordero con Piel de Lobo, intenso y de buen cuerpo.",
        "category": "Vinos",
        "image": "/imagenes/cordero_con_píel_de_lobo.webp",
        "rating": {"rate": 4.3, "count": 37},
        "en_oferta": True,
        "precio_oferta": 3150,
        "activo": True,
    },
    {
        "id": 7,
        "title": "Vino Don David",
        "price": 4200,
        "description": "Vino Don David, aromático y de final persistente.",
        "category": "Vinos",
        "image": "/imagenes/don_david.webp",
        "rating": {"rate": 4.4, "count": 61},
        "en_oferta": True,
        "precio_oferta": 3780,
        "activo": True,
    },
    {
        "id": 8,
        "title": "Estancia Mendoza",
        "price": 2600,
        "description": "Estancia Mendoza, varietal joven y fresco.",
        "category": "Vinos",
        "image": "/imagenes/estancia_mendoza.webp",
        "rating": {"rate": 3.9, "count": 28},
        "en_oferta": False,
        "precio_oferta": None,
        "activo": True,
    },
    {
        "id": 9,
        "title": "Vino Etnia",
        "price": 3000,
        "description": "Vino Etnia, expresión frutal con taninos suaves.",
        "category": "Vinos",
        "image": "/imagenes/etnia.webp",
        "rating": {"rate": 4.0, "count": 33},
        "en_oferta": False,
        "precio_oferta": None,
        "activo": True,
    },
    {
        "id": 10,
        "title": "Vino Nampe",
        "price": 3400,
        "description": "Vino Nampe, de carácter intenso y notas especiadas.",
        "category": "Vinos",
        "image": "/imagenes/nampe.webp",
        "rating": {"rate": 4.2, "count": 24},
        "en_oferta": False,
        "precio_oferta": None,
        "activo": True,
    },
    {
        "id": 11,
        "title": "Santa Julia",
        "price": 2900,
        "description": "Santa Julia, fresco y liviano, ideal para el día a día.",
        "category": "Vinos",
        "image": "/imagenes/santa_julia.webp",
        "rating": {"rate": 4.1, "count": 55},
        "en_oferta": True,
        "precio_oferta": 2590,
        "activo": True,
    },
]


def main() -> None:
    session = SessionLocal()
    try:
        for producto in PRODUCTOS:
            valores = {
                "id": producto["id"],
                "title": producto["title"],
                "price": producto["price"],
                "description": producto["description"],
                "category": producto["category"],
                "image": producto["image"],
                "rating_rate": producto["rating"]["rate"],
                "rating_count": producto["rating"]["count"],
                "en_oferta": producto["en_oferta"],
                "precio_oferta": producto["precio_oferta"],
                "activo": producto.get("activo", True),
            }
            if producto.get("stock") is not None:
                valores["stock"] = producto["stock"]
            sentencia = insert(ProductoDB).values(**valores)
            sentencia = sentencia.on_conflict_do_update(
                index_elements=["id"],
                set_={k: v for k, v in valores.items() if k not in {"id", "stock"}},
            )
            session.execute(sentencia)

        session.commit()
        # Los upserts usan ids explícitos: alinear la secuencia para que el próximo
        # producto creado desde el panel no colisione con uno sembrado.
        session.execute(
            text(
                "SELECT setval(pg_get_serial_sequence('productos', 'id'), "
                "COALESCE((SELECT MAX(id) FROM productos), 1))"
            )
        )
        session.commit()
        print(f"{len(PRODUCTOS)} productos verificados en PostgreSQL")
    finally:
        session.close()


if __name__ == "__main__":
    main()
