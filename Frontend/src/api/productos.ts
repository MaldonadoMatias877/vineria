import { leerError } from './error';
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
  stock: number;
}

export async function obtenerProductos(): Promise<Producto[]> {
  const respuesta = await fetch(`${API_BASE}/productos`, { cache: 'no-store' });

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
    throw new Error(await leerError(respuesta, `Error ${respuesta.status}`));
  }

  return (await respuesta.json()) as Producto;
}

export interface ProductoActualizar {
  title?: string;
  price?: number;
  description?: string;
  category?: string;
  image?: string;
  rating?: { rate: number; count: number };
  en_oferta?: boolean;
  precio_oferta?: number | null;
  stock?: number;
  stock_esperado?: number;
}

export async function actualizarProducto(
  id: number,
  datos: ProductoActualizar,
): Promise<Producto> {
  const respuesta = await fetch(`${API_BASE}/productos/${id}`, {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(datos),
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta, `Error ${respuesta.status}`));
  }

  return (await respuesta.json()) as Producto;
}

export async function actualizarStock(
  id: number,
  stock: number,
  stockEsperado?: number,
): Promise<Producto> {
  const respuesta = await fetch(`${API_BASE}/productos/${id}/stock`, {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ stock, stock_esperado: stockEsperado }),
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta, `Error ${respuesta.status}`));
  }

  return (await respuesta.json()) as Producto;
}

export async function eliminarProducto(id: number): Promise<void> {
  const respuesta = await fetch(`${API_BASE}/productos/${id}`, {
    method: 'DELETE',
    credentials: 'include',
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta, `Error ${respuesta.status}`));
  }
}
