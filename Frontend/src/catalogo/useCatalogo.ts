import { useContext } from 'react';
import { CatalogoContext } from './contexto';
import type { CatalogoContextValue } from './contexto';

export function useCatalogo(): CatalogoContextValue {
  const contexto = useContext(CatalogoContext);

  if (!contexto) {
    throw new Error('useCatalogo debe usarse dentro de CatalogoProvider');
  }

  return contexto;
}
