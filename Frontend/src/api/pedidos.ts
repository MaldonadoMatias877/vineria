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

async function leerError(respuesta: Response): Promise<string> {
  try {
    const cuerpo: unknown = await respuesta.json();
    if (typeof cuerpo === 'object' && cuerpo !== null && 'detail' in cuerpo) {
      const detalle = (cuerpo as { detail: unknown }).detail;
      if (typeof detalle === 'string') return detalle;
      if (Array.isArray(detalle)) {
        return detalle
          .map((item) => {
            if (typeof item === 'object' && item !== null && 'msg' in item) {
              return String((item as { msg: unknown }).msg);
            }
            return 'Dato inválido';
          })
          .join('. ');
      }
    }
  } catch {
    // sin JSON
  }
  return `Error ${respuesta.status}`;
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
    throw new Error(await leerError(respuesta));
  }

  return (await respuesta.json()) as PedidoCreado;
}
