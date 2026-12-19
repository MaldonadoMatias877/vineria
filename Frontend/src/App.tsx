import { useEffect, useState } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import BotonVolverArriba from './components/BotonVolverArriba';
import BotonWhatsapp from './components/BotonWhatsapp';
import Footer from './components/Footer';
import Admin from './pages/Admin';
import Home from './pages/Home';
import Ingresar from './pages/Ingresar';
import Registro from './pages/Registro';
import { cerrarSesionApi, obtenerSesionActual } from './api/usuarios';
import { limpiarSesionLegacy } from './sesion';
import type { SesionIniciada } from './types/usuario';

function App() {
  const [usuario, setUsuario] = useState<SesionIniciada['usuario'] | null>(null);
  const [verificandoSesion, setVerificandoSesion] = useState(true);

  useEffect(() => {
    let vigente = true;
    limpiarSesionLegacy();

    obtenerSesionActual()
      .then((actual) => {
        if (vigente) setUsuario(actual);
      })
      .catch(() => {
        if (vigente) setUsuario(null);
      })
      .finally(() => {
        if (vigente) setVerificandoSesion(false);
      });

    return () => {
      vigente = false;
    };
  }, []);

  function iniciarSesion(sesion: SesionIniciada) {
    setUsuario(sesion.usuario);
  }

  function cerrarSesion() {
    void cerrarSesionApi();
    setUsuario(null);
  }

  if (verificandoSesion) {
    return <p className="sesion-cargando">Cargando…</p>;
  }

  return (
    <>
      <Routes>
        <Route
          path="/"
          element={<Home usuario={usuario} onSalir={cerrarSesion} />}
        />
        <Route
          path="/registro"
          element={usuario ? <Navigate to="/" replace /> : <Registro onRegistrar={iniciarSesion} />}
        />
        <Route
          path="/ingresar"
          element={
            usuario ? (
              <Navigate to="/" replace />
            ) : (
              <Ingresar onIngresar={iniciarSesion} />
            )
          }
        />
        <Route
          path="/admin"
          element={
            usuario?.es_admin ? (
              <Admin />
            ) : (
              <Navigate to="/" replace />
            )
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <Footer />
      <BotonVolverArriba />
      <BotonWhatsapp />
    </>
  );
}

export default App;
