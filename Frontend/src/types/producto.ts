export interface Valoracion {
  rate: number;
  count: number;
}

export interface Producto {
  id: number;
  title: string;
  price: number;
  description: string;
  category: string;
  image: string;
  rating: Valoracion;
  en_oferta?: boolean;
  precio_oferta?: number | null;
  stock: number;
}
