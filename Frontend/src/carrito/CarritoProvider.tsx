import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { useCatalogo } from '../catalogo/useCatalogo';
import { precioEfectivo } from '../formato';
import { CarritoContext } from './contexto';
import type { ItemCarrito } from './contexto';
import type { Producto } from '../types/producto';

const CLAVE_CARRITO_LEGACY = 'vineria:carrito';

export function CarritoProvider({ children }: { children: ReactNode }) {
  const { productos, cargando } = useCatalogo();
  const [itemsCrudos, setItemsCrudos] = useState<ItemCarrito[]>([]);

  useEffect(() => {
    localStorage.removeItem(CLAVE_CARRITO_LEGACY);
  }, []);

  // El carrito siempre refleja el stock vigente del catálogo sin duplicar estado.
  const items = useMemo(() => {
    if (cargando) return itemsCrudos;
    const porId = new Map(productos.map((producto) => [producto.id, producto]));
    return itemsCrudos.flatMap((item) => {
      const vigente = porId.get(item.producto.id);
      if (!vigente || vigente.stock <= 0) return [];
      return [{ producto: vigente, cantidad: Math.min(item.cantidad, vigente.stock) }];
    });
  }, [itemsCrudos, productos, cargando]);

  const agregar = useCallback(
    (producto: Producto, cantidad = 1): boolean => {
      const existente = items.find((item) => item.producto.id === producto.id);
      const actual = existente?.cantidad ?? 0;
      const destino = Math.min(actual + cantidad, producto.stock);
      if (destino <= actual || producto.stock <= 0 || cantidad <= 0) {
        return false;
      }

      setItemsCrudos((actuales) => {
        if (actuales.some((item) => item.producto.id === producto.id)) {
          return actuales.map((item) =>
            item.producto.id === producto.id
              ? { ...item, cantidad: Math.min(item.cantidad + cantidad, producto.stock) }
              : item,
          );
        }
        return [
          ...actuales,
          { producto, cantidad: Math.min(cantidad, producto.stock) },
        ];
      });
      return true;
    },
    [items],
  );

  const quitar = useCallback((id: number) => {
    setItemsCrudos((actuales) => actuales.filter((item) => item.producto.id !== id));
  }, []);

  const cambiarCantidad = useCallback((id: number, cantidad: number) => {
    setItemsCrudos((actuales) =>
      actuales.flatMap((item) => {
        if (item.producto.id !== id) return [item];
        const nueva = Math.min(cantidad, item.producto.stock);
        return nueva <= 0 ? [] : [{ ...item, cantidad: nueva }];
      }),
    );
  }, []);

  const vaciar = useCallback(() => setItemsCrudos([]), []);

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
