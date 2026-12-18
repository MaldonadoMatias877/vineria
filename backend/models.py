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


class ProductoCrear(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    price: float = Field(gt=0, le=1_000_000)
    description: str = Field(min_length=1, max_length=2000)
    category: str = Field(min_length=1, max_length=60)
    image: str = Field(min_length=1, max_length=255)
    rating: Valoracion = Field(default_factory=Valoracion)
    en_oferta: bool = False
    precio_oferta: float | None = Field(default=None, gt=0, le=1_000_000)

    @field_validator("image")
    @classmethod
    def validar_imagen(cls, valor: str) -> str:
        imagen = valor.strip()
        if not imagen.startswith("/imagenes/"):
            raise ValueError("La imagen debe ser una ruta relativa bajo /imagenes/")
        if ".." in imagen or not imagen.lower().endswith(
            (".webp", ".png", ".jpg", ".jpeg")
        ):
            raise ValueError("Ruta de imagen no válida")
        return imagen

    @model_validator(mode="after")
    def validar_oferta(self) -> "ProductoCrear":
        if self.precio_oferta is None:
            return self
        if not self.en_oferta:
            raise ValueError("precio_oferta requiere en_oferta=true")
        if self.precio_oferta >= self.price:
            raise ValueError("precio_oferta debe ser menor que price")
        return self


class UsuarioCrear(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    email: EmailStr
    telefono: str = Field(min_length=6, max_length=30)
    password: str = Field(min_length=8, max_length=128)


class UsuarioIngreso(BaseModel):
    email: EmailStr
    password: str


class Usuario(BaseModel):
    id: int
    nombre: str
    email: EmailStr
    telefono: str
    es_admin: bool = False


class SesionIniciada(BaseModel):
    usuario: Usuario
