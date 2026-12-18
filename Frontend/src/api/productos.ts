import type { Producto } from '../types/producto';

const API_BASE = '/api';

export interface ProductoNuevo {
  title: string;
  price: number;
  description: string;
  category: string;
  image: string;
  rating: { rate: number; count: number };
  en_oferta: boolean;
  precio_oferta: number | null;
}

async function leerError(respuesta: Response): Promise<string> {
  try {
    const cuerpo: unknown = await respuesta.json();
    if (typeof cuerpo === 'object' && cuerpo !== null && 'detail' in cuerpo) {
      const detalle = (cuerpo as { detail: unknown }).detail;
      if (typeof detalle === 'string') return detalle;
    }
  } catch {
    // sin JSON
  }
  return `Error ${respuesta.status}`;
}

export async function obtenerProductos(): Promise<Producto[]> {
  const respuesta = await fetch(`${API_BASE}/productos`);

  if (!respuesta.ok) {
    throw new Error(`Error ${respuesta.status} al consultar los productos`);
  }

  return (await respuesta.json()) as Producto[];
}

export async function crearProducto(datos: ProductoNuevo): Promise<Producto> {
  const respuesta = await fetch(`${API_BASE}/productos`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(datos),
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta));
  }

  return (await respuesta.json()) as Producto;
}

export async function eliminarProducto(id: number): Promise<void> {
  const respuesta = await fetch(`${API_BASE}/productos/${id}`, {
    method: 'DELETE',
    credentials: 'include',
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta));
  }
}
