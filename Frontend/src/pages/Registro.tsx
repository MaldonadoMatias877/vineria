import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { obtenerEstadoRegistro, registrarUsuario } from '../api/usuarios';
import type { SesionIniciada } from '../types/usuario';
import './Auth.css';

interface RegistroProps {
  onRegistrar: (sesion: SesionIniciada) => void;
}

function Registro({ onRegistrar }: RegistroProps) {
  const navigate = useNavigate();

  const [nombre, setNombre] = useState('');
  const [email, setEmail] = useState('');
  const [telefonoLocal, setTelefonoLocal] = useState('');
  const [password, setPassword] = useState('');
  const [confirmarPassword, setConfirmarPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [primerUsuario, setPrimerUsuario] = useState(false);

  useEffect(() => {
    let vigente = true;

    obtenerEstadoRegistro()
      .then((estado) => {
        if (vigente) setPrimerUsuario(estado.primer_usuario);
      })
      .catch(() => {
        // Si falla la consulta, se muestra el formulario normal.
      });

    return () => {
      vigente = false;
    };
  }, []);

  async function alEnviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setError(null);

    const digitosTelefono = telefonoLocal.replace(/\D/g, '');
    if (digitosTelefono.length < 10 || digitosTelefono.length > 12) {
      setError('Ingresá un número de celular válido (10 a 12 dígitos)');
      return;
    }

    const tieneMinuscula = /[a-z]/.test(password);
    const tieneMayuscula = /[A-Z]/.test(password);
    const tieneNumero = /\d/.test(password);
    if (!tieneMinuscula || !tieneMayuscula || !tieneNumero) {
      setError(
        'La contraseña debe tener al menos una mayúscula, una minúscula y un número'
      );
      return;
    }

    if (password !== confirmarPassword) {
      setError('Las contraseñas no coinciden');
      return;
    }

    setEnviando(true);

    try {
      const telefono = `+549${digitosTelefono}`;
      const sesion = await registrarUsuario({ nombre, email, telefono, password });
      onRegistrar(sesion);
      navigate(sesion.usuario.es_admin ? '/admin' : '/');
    } catch (fallo) {
      setError(
        fallo instanceof Error
          ? fallo.message
          : 'No se pudo completar el registro'
      );
    } finally {
      setEnviando(false);
    }
  }

  return (
    <main className="auth">
      <form className="auth__tarjeta" onSubmit={alEnviar}>
        <Link to="/" className="auth__volver">
          ← Volver al inicio
        </Link>
        <h1 className="auth__titulo">
          {primerUsuario ? 'Crear cuenta de Administrador' : 'Crear cuenta'}
        </h1>
        <p className="auth__subtitulo">
          Registrate para ingresar a la tienda.
        </p>

        <label className="campo">
          <span>Nombre</span>
          <input
            type="text"
            value={nombre}
            onChange={(evento) => setNombre(evento.target.value)}
            required
            minLength={1}
            maxLength={80}
            autoComplete="name"
          />
        </label>

        <div className="campo">
          <label htmlFor="telefono-local">Teléfono</label>
          <div className="campo__telefono">
            <span className="campo__prefijo" aria-label="Prefijo Argentina">
              +549
            </span>
            <input
              id="telefono-local"
              type="tel"
              value={telefonoLocal}
              onChange={(evento) => setTelefonoLocal(evento.target.value)}
              required
              minLength={10}
              maxLength={14}
              autoComplete="tel-national"
              placeholder="388-444-4444"
              inputMode="numeric"
            />
          </div>
        </div>

        <label className="campo">
          <span>Email</span>
          <input
            type="email"
            value={email}
            onChange={(evento) => setEmail(evento.target.value)}
            required
            autoComplete="email"
          />
        </label>

        <label className="campo">
          <span>Contraseña</span>
          <input
            type="password"
            value={password}
            onChange={(evento) => setPassword(evento.target.value)}
            required
            minLength={8}
            maxLength={128}
            autoComplete="new-password"
          />
          <span className="campo__ayuda">
            Mínimo 8 caracteres, una mayúscula, una minúscula y un número.
          </span>
        </label>

        <label className="campo">
          <span>Confirmar contraseña</span>
          <input
            type="password"
            value={confirmarPassword}
            onChange={(evento) => setConfirmarPassword(evento.target.value)}
            required
            minLength={8}
            maxLength={128}
            autoComplete="new-password"
          />
        </label>

        {error && (
          <p className="auth__error" role="alert">
            {error}
          </p>
        )}

        <button
          type="submit"
          className="boton boton--primario auth__enviar"
          disabled={enviando}
        >
          {enviando ? 'Registrando…' : 'Registrarse'}
        </button>

        <p className="auth__pie">
          ¿Ya tenés cuenta? <Link to="/ingresar">Ingresá</Link>
        </p>
      </form>
    </main>
  );
}

export default Registro;
