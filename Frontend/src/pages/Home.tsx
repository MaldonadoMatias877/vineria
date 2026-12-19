import { useRef, useState } from 'react';
import type { CSSProperties } from 'react';
import { Link } from 'react-router-dom';
import CarritoResumen from '../components/CarritoResumen';
import CarruselOfertas from '../components/CarruselOfertas';
import ProductGrid from '../components/ProductGrid';
import type { Usuario } from '../types/usuario';
import './Home.css';

const CATEGORIAS = [
  'Cervezas',
  'Vinos',
  'Gaseosas',
  'Jugos',
  'Energizantes',
] as const;

type Categoria = (typeof CATEGORIAS)[number];

interface HomeProps {
  usuario: Usuario | null;
  onSalir: () => void;
}

function Home({ usuario, onSalir }: HomeProps) {
  const [categoriaActiva, setCategoriaActiva] = useState<Categoria | null>(null);
  const [menuAbierto, setMenuAbierto] = useState(false);
  const productosRef = useRef<HTMLElement>(null);

  function seleccionarCategoria(categoria: Categoria) {
    const nueva = categoriaActiva === categoria ? null : categoria;
    setCategoriaActiva(nueva);
    setMenuAbierto(false);
    if (nueva) {
      productosRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function claseBoton(categoria: Categoria) {
    return [
      'boton',
      'boton--secundario',
      'categorias__boton',
      categoriaActiva === categoria ? 'categorias__boton--activo' : '',
    ]
      .filter(Boolean)
      .join(' ');
  }

  return (
    <main className="inicio">
      <div className="inicio__barra">
        <h1 className="inicio__kicker">Vinería Gonzalito</h1>

        {usuario ? (
          <div className="inicio__acciones">
            <span className="inicio__saludo">Hola, {usuario.nombre}</span>
            {usuario.es_admin && (
              <Link to="/admin" className="boton boton--secundario">
                Administrar
              </Link>
            )}
            <button
              type="button"
              className="boton boton--secundario"
              onClick={onSalir}
            >
              Salir
            </button>
          </div>
        ) : (
          <div className="inicio__acciones">
            <Link to="/registro" className="boton boton--secundario">
              Registrarse
            </Link>
            <Link to="/ingresar" className="boton boton--primario">
              Ingresar
            </Link>
          </div>
        )}
      </div>

      <nav className="categorias" aria-label="Categorías de productos">
        <div className="categorias__desktop">
          {CATEGORIAS.map((categoria) => (
            <button
              key={categoria}
              type="button"
              className={claseBoton(categoria)}
              aria-pressed={categoriaActiva === categoria}
              onClick={() => seleccionarCategoria(categoria)}
            >
              {categoria}
            </button>
          ))}
        </div>

        <div className="categorias__movil">
          <div className="categorias__separador">
            <button
              type="button"
              className="categorias__toggle"
              aria-expanded={menuAbierto}
              aria-controls="menu-categorias"
              aria-label={menuAbierto ? 'Cerrar categorías' : 'Abrir categorías'}
              onClick={() => setMenuAbierto((abierto) => !abierto)}
            >
              <span aria-hidden="true">{menuAbierto ? '✕' : '☰'}</span>
            </button>
            <span className="categorias__etiqueta">
              {categoriaActiva ?? 'Categorías'}
            </span>
          </div>

          <ul
            id="menu-categorias"
            className={`categorias__lista${menuAbierto ? ' categorias__lista--abierta' : ''}`}
            aria-hidden={!menuAbierto}
            inert={!menuAbierto}
          >
            {CATEGORIAS.map((categoria, index) => (
              <li key={categoria} style={{ '--i': index } as CSSProperties}>
                <button
                  type="button"
                  className={claseBoton(categoria)}
                  aria-pressed={categoriaActiva === categoria}
                  onClick={() => seleccionarCategoria(categoria)}
                >
                  {categoria}
                </button>
              </li>
            ))}
          </ul>
        </div>
      </nav>

      <CarruselOfertas />

      <CarritoResumen usuario={usuario} />
      <section ref={productosRef} className="productos-seccion">
        <ProductGrid
          categoria={categoriaActiva}
          onLimpiarFiltro={() => setCategoriaActiva(null)}
        />
      </section>
    </main>
  );
}

export default Home;
