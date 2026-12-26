import { createContext } from 'react';
import type { Producto } from '../types/producto';

export interface CatalogoContextValue {
  productos: Producto[];
  cargando: boolean;
  refrescando: boolean;
  error: string | null;
  refrescar: () => Promise<void>;
  reemplazarProducto: (producto: Producto) => void;
  quitarProducto: (id: number) => void;
}

export const CatalogoContext = createContext<CatalogoContextValue | null>(null);
