import { useCallback, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { obtenerProductos } from '../api/productos';
import type { Producto } from '../types/producto';
import { CatalogoContext } from './contexto';

const MENSAJE_ERROR =
  'No se pudieron cargar los productos. Verificá que el backend esté corriendo.';

export function CatalogoProvider({ children }: { children: ReactNode }) {
  const [productos, setProductos] = useState<Producto[]>([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let vigente = true;

    obtenerProductos()
      .then((datos) => {
        if (vigente) setProductos(datos);
      })
      .catch(() => {
        if (vigente) setError(MENSAJE_ERROR);
      })
      .finally(() => {
        if (vigente) setCargando(false);
      });

    return () => {
      vigente = false;
    };
  }, []);

  const refrescar = useCallback(async () => {
    setCargando(true);
    setError(null);
    try {
      const datos = await obtenerProductos();
      setProductos(datos);
    } catch {
      setError(MENSAJE_ERROR);
    } finally {
      setCargando(false);
    }
  }, []);

  const reemplazarProducto = useCallback((producto: Producto) => {
    setProductos((actuales) =>
      [...actuales.filter((item) => item.id !== producto.id), producto].sort(
        (a, b) => a.id - b.id,
      ),
    );
  }, []);

  const quitarProducto = useCallback((id: number) => {
    setProductos((actuales) => actuales.filter((item) => item.id !== id));
  }, []);

  const valor = useMemo(
    () => ({
      productos,
      cargando,
      error,
      refrescar,
      reemplazarProducto,
      quitarProducto,
    }),
    [productos, cargando, error, refrescar, reemplazarProducto, quitarProducto],
  );

  return (
    <CatalogoContext.Provider value={valor}>{children}</CatalogoContext.Provider>
  );
}
