import type { Producto } from './types/producto';

export const formatearPrecio = new Intl.NumberFormat('es-AR', {
  style: 'currency',
  currency: 'ARS',
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
});

export function precioEfectivo(producto: Producto): number {
  return producto.en_oferta && producto.precio_oferta != null
    ? producto.precio_oferta
    : producto.price;
}
