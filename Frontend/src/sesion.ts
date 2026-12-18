// La sesión ya no se guarda en localStorage: vive en una cookie HttpOnly.
// Esta limpieza elimina tokens viejos de versiones anteriores.
const CLAVES_LEGADAS = ['vineria:sesion', 'vineria:usuario'];

export function limpiarSesionLegacy(): void {
  for (const clave of CLAVES_LEGADAS) {
    try {
      localStorage.removeItem(clave);
    } catch {
      // localStorage puede estar deshabilitado; no es crítico.
    }
  }
}
