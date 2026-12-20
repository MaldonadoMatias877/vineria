import { useEffect, useState } from 'react';

const API_BASE = '/api';
const LIMITE_MENSAJE = 1000;

export interface ConfigWhatsapp {
  numero: string | null;
}

let configuracionPromise: Promise<ConfigWhatsapp> | null = null;

export function obtenerConfiguracionWhatsapp(): Promise<ConfigWhatsapp> {
  if (!configuracionPromise) {
    configuracionPromise = fetch(`${API_BASE}/config/whatsapp`, {
      credentials: 'include',
    })
      .then((respuesta) => {
        if (!respuesta.ok) throw new Error(`Error ${respuesta.status}`);
        return respuesta.json() as Promise<ConfigWhatsapp>;
      })
      .catch(() => ({ numero: null }));
  }
  return configuracionPromise;
}

export function crearLinkWhatsapp(
  mensaje: string,
  numero: string | null | undefined,
): string | null {
  const digits = (numero ?? '').replace(/\D/g, '');
  if (digits.length < 8 || digits.length > 15) {
    return null;
  }
  const texto = mensaje.slice(0, LIMITE_MENSAJE);
  return `https://wa.me/${digits}?text=${encodeURIComponent(texto)}`;
}

export function useNumeroWhatsapp(): string | null {
  const [numero, setNumero] = useState<string | null>(null);

  useEffect(() => {
    let vigente = true;
    obtenerConfiguracionWhatsapp().then((config) => {
      if (vigente) setNumero(config.numero);
    });
    return () => {
      vigente = false;
    };
  }, []);

  return numero;
}
