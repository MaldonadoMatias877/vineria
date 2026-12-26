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
  const [refrescando, setRefrescando] = useState(false);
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

  // Refrescar no cambia `cargando`: así la grilla, el carrito y el carrusel
  // conservan su estado mientras se traen los datos actualizados.
  const refrescar = useCallback(async () => {
    setRefrescando(true);
    setError(null);
    try {
      const datos = await obtenerProductos();
      setProductos(datos);
    } catch {
      setError(MENSAJE_ERROR);
    } finally {
      setRefrescando(false);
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
      refrescando,
      error,
      refrescar,
      reemplazarProducto,
      quitarProducto,
    }),
    [
      productos,
      cargando,
      refrescando,
      error,
      refrescar,
      reemplazarProducto,
      quitarProducto,
    ],
  );

  return (
    <CatalogoContext.Provider value={valor}>{children}</CatalogoContext.Provider>
  );
}
