import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { precioEfectivo } from '../formato';
import { CarritoContext } from './contexto';
import type { ItemCarrito } from './contexto';
import type { Producto } from '../types/producto';

const CLAVE_CARRITO_LEGACY = 'vineria:carrito';

export function CarritoProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ItemCarrito[]>([]);

  useEffect(() => {
    localStorage.removeItem(CLAVE_CARRITO_LEGACY);
  }, []);

  const agregar = useCallback((producto: Producto) => {
    setItems((actuales) => {
      const existente = actuales.find(
        (item) => item.producto.id === producto.id,
      );

      if (existente) {
        return actuales.map((item) =>
          item.producto.id === producto.id
            ? { ...item, cantidad: item.cantidad + 1 }
            : item,
        );
      }

      return [...actuales, { producto, cantidad: 1 }];
    });
  }, []);

  const quitar = useCallback((id: number) => {
    setItems((actuales) => actuales.filter((item) => item.producto.id !== id));
  }, []);

  const cambiarCantidad = useCallback((id: number, cantidad: number) => {
    setItems((actuales) =>
      cantidad <= 0
        ? actuales.filter((item) => item.producto.id !== id)
        : actuales.map((item) =>
            item.producto.id === id ? { ...item, cantidad } : item,
          ),
    );
  }, []);

  const vaciar = useCallback(() => setItems([]), []);

  const valor = useMemo(
    () => ({
      items,
      cantidadTotal: items.reduce((suma, item) => suma + item.cantidad, 0),
      total: items.reduce(
        (suma, item) => suma + precioEfectivo(item.producto) * item.cantidad,
        0,
      ),
      agregar,
      quitar,
      cambiarCantidad,
      vaciar,
    }),
    [items, agregar, quitar, cambiarCantidad, vaciar],
  );

  return (
    <CarritoContext.Provider value={valor}>{children}</CarritoContext.Provider>
  );
}
