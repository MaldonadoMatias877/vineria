import { leerError } from './error';

const API_BASE = '/api';

export interface ItemPedido {
  producto_id: number;
  cantidad: number;
}

export interface PedidoCreado {
  codigo: string;
  whatsapp_texto: string;
  total: number;
  items: Array<{
    producto_id: number;
    cantidad: number;
    titulo: string;
    precio_unitario: number;
    subtotal: number;
  }>;
}

export type EstadoPedido = 'pendiente' | 'confirmado' | 'cancelado' | 'expirado';
export type NuevoEstadoPedido = Extract<EstadoPedido, 'confirmado' | 'cancelado'>;

export interface PedidoDetalleVista {
  producto_id: number;
  titulo: string;
  cantidad: number;
  precio_unitario: number;
  subtotal: number;
}

export interface PedidoVista {
  id: number;
  codigo: string;
  creado_en: string;
  total: number;
  estado: EstadoPedido;
  whatsapp_texto: string;
  items: PedidoDetalleVista[];
}

export async function crearPedido(
  items: ItemPedido[],
  nombre?: string,
): Promise<PedidoCreado> {
  const respuesta = await fetch(`${API_BASE}/pedidos`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ items, nombre }),
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta, `Error ${respuesta.status}`));
  }

  return (await respuesta.json()) as PedidoCreado;
}

export async function listarPedidos(): Promise<PedidoVista[]> {
  const respuesta = await fetch(`${API_BASE}/pedidos`, {
    credentials: 'include',
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta, `Error ${respuesta.status}`));
  }

  return (await respuesta.json()) as PedidoVista[];
}

export async function cambiarEstadoPedido(
  id: number,
  estado: NuevoEstadoPedido,
): Promise<PedidoVista> {
  const respuesta = await fetch(`${API_BASE}/pedidos/${id}`, {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ estado }),
  });

  if (!respuesta.ok) {
    throw new Error(await leerError(respuesta, `Error ${respuesta.status}`));
  }

  return (await respuesta.json()) as PedidoVista;
}
