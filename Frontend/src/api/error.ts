export async function leerError(respuesta: Response, porDefecto = 'Ocurrió un error inesperado'): Promise<string> {
  try {
    const cuerpo: unknown = await respuesta.json();

    if (typeof cuerpo === 'object' && cuerpo !== null && 'detail' in cuerpo) {
      const detalle = (cuerpo as { detail: unknown }).detail;

      if (typeof detalle === 'string') {
        return detalle;
      }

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
    // La respuesta no traía JSON.
  }

  return porDefecto;
}
