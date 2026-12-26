from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class Valoracion(BaseModel):
    rate: float = Field(default=0, ge=0, le=5)
    count: int = Field(default=0, ge=0)


class Producto(BaseModel):
    id: int
    title: str
    price: float
    description: str
    category: str
    image: str
    rating: Valoracion
    en_oferta: bool = False
    precio_oferta: float | None = None
    stock: int = 0


def _validar_imagen(valor: str) -> str:
    imagen = valor.strip()
    if not imagen.startswith("/imagenes/"):
        raise ValueError("La imagen debe ser una ruta relativa bajo /imagenes/")
    if ".." in imagen or not imagen.lower().endswith(
        (".webp", ".png", ".jpg", ".jpeg")
    ):
        raise ValueError("Ruta de imagen no válida")
    return imagen


def _validar_oferta(en_oferta: bool, price: float, precio_oferta: float | None) -> None:
    if precio_oferta is None:
        return
    if not en_oferta:
        raise ValueError("precio_oferta requiere en_oferta=true")
    if precio_oferta >= price:
        raise ValueError("precio_oferta debe ser menor que price")


class ProductoCrear(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    price: float = Field(gt=0, le=1_000_000)
    description: str = Field(min_length=1, max_length=2000)
    category: str = Field(min_length=1, max_length=60)
    image: str = Field(min_length=1, max_length=255)
    rating: Valoracion = Field(default_factory=Valoracion)
    en_oferta: bool = False
    precio_oferta: float | None = Field(default=None, gt=0, le=1_000_000)
    stock: int = Field(gt=0)

    @field_validator("image")
    @classmethod
    def validar_imagen(cls, valor: str) -> str:
        return _validar_imagen(valor)

    @model_validator(mode="after")
    def validar_oferta(self) -> "ProductoCrear":
        _validar_oferta(self.en_oferta, self.price, self.precio_oferta)
        return self


class UsuarioCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    email: EmailStr
    telefono: str = Field(min_length=6, max_length=30)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("telefono")
    @classmethod
    def validar_telefono(cls, valor: str) -> str:
        telefono = valor.strip()
        if telefono.startswith("+549"):
            digitos = telefono[4:]
        elif telefono.startswith("549"):
            digitos = telefono[3:]
        else:
            raise ValueError("El teléfono debe comenzar con +549")

        if not digitos.isdigit() or not (10 <= len(digitos) <= 12):
            raise ValueError(
                "El teléfono debe tener prefijo +549 y entre 10 y 12 dígitos"
            )
        return f"+549{digitos}"

    @field_validator("password")
    @classmethod
    def validar_password(cls, valor: str) -> str:
        if not any(caracter.islower() for caracter in valor):
            raise ValueError("La contraseña debe incluir al menos una minúscula")
        if not any(caracter.isupper() for caracter in valor):
            raise ValueError("La contraseña debe incluir al menos una mayúscula")
        if not any(caracter.isdigit() for caracter in valor):
            raise ValueError("La contraseña debe incluir al menos un número")
        return valor


class UsuarioIngreso(BaseModel):
    email: EmailStr
    password: str


class Usuario(BaseModel):
    id: int
    nombre: str
    email: EmailStr
    telefono: str
    es_admin: bool = False


class PedidoItem(BaseModel):
    producto_id: int = Field(gt=0)
    cantidad: int = Field(gt=0, le=100)


class PedidoCrear(BaseModel):
    items: list[PedidoItem] = Field(min_length=1, max_length=50)
    nombre: str | None = Field(default=None, max_length=80)

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        nombre = valor.strip()
        return nombre or None

    @model_validator(mode="after")
    def validar_items_unicos(self) -> "PedidoCrear":
        ids = [item.producto_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("No se puede repetir un producto en el pedido")
        return self


class PedidoCreado(BaseModel):
    codigo: str
    whatsapp_texto: str
    total: float
    items: list[dict[str, object]]


class PedidoDetalleVista(BaseModel):
    producto_id: int
    titulo: str
    cantidad: int
    precio_unitario: float
    subtotal: float


class PedidoVista(BaseModel):
    id: int
    codigo: str
    creado_en: datetime
    total: float
    estado: str
    whatsapp_texto: str
    items: list[PedidoDetalleVista]


class PedidoEstadoActualizar(BaseModel):
    estado: Literal["confirmado", "cancelado"]


class StockActualizar(BaseModel):
    stock: int = Field(ge=0)
    stock_esperado: int | None = Field(default=None, ge=0)


class ProductoActualizar(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    price: float | None = Field(default=None, gt=0, le=1_000_000)
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    category: str | None = Field(default=None, min_length=1, max_length=60)
    image: str | None = Field(default=None, min_length=1, max_length=255)
    rating: Valoracion | None = None
    en_oferta: bool | None = None
    precio_oferta: float | None = Field(default=None, gt=0, le=1_000_000)
    stock: int | None = Field(default=None, ge=0)
    stock_esperado: int | None = Field(default=None, ge=0)

    @field_validator("title", "description", "category")
    @classmethod
    def limpiar_texto(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        limpio = valor.strip()
        if not limpio:
            raise ValueError("El campo no puede estar vacío")
        return limpio

    @field_validator("image")
    @classmethod
    def validar_imagen(cls, valor: str | None) -> str | None:
        return None if valor is None else _validar_imagen(valor)

    @model_validator(mode="after")
    def validar_precio_oferta(self) -> "ProductoActualizar":
        if self.en_oferta is False and self.precio_oferta is not None:
            raise ValueError("precio_oferta requiere en_oferta=true")
        if self.price is not None:
            _validar_oferta(True, self.price, self.precio_oferta)
        return self


class SesionIniciada(BaseModel):
    usuario: Usuario
