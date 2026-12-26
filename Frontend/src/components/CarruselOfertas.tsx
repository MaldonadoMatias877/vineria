import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { useCarrito } from '../carrito/useCarrito';
import { useCatalogo } from '../catalogo/useCatalogo';
import { formatearPrecio } from '../formato';
import type { Producto } from '../types/producto';
import './CarruselOfertas.css';

function CarruselOfertas() {
  const { productos } = useCatalogo();
  const ofertas = useMemo(
    () => productos.filter((p) => p.en_oferta && p.precio_oferta != null).slice(0, 4),
    [productos],
  );
  // Cambiar la cantidad de ofertas reinicia el carrusel: si `posicion` quedara
  // por encima del nuevo total, la pista se saldría de rango y el avance se detendría.
  return <CarruselContenido key={ofertas.length} ofertas={ofertas} />;
}

function CarruselContenido({ ofertas }: { ofertas: Producto[] }) {
  const [posicion, setPosicion] = useState(1);
  const [agregadoId, setAgregadoId] = useState<number | null>(null);
  const [pausado, setPausado] = useState(false);
  const [interaccion, setInteraccion] = useState(0);
  const [arrastre, setArrastre] = useState(0);
  const [arrastrando, setArrastrando] = useState(false);
  const [sinTransicion, setSinTransicion] = useState(false);
  const temporizador = useRef<number | null>(null);
  const prefiereMovimientoReducido = useRef(false);
  const toqueInicio = useRef<{ x: number; y: number } | null>(null);
  const { agregar } = useCarrito();

  const total = ofertas.length;
  const indiceSeguro = total > 0
    ? (((posicion - 1) % total) + total) % total
    : 0;
  const slides = total > 0
    ? [ofertas[total - 1], ...ofertas, ofertas[0]]
    : [];

  useEffect(() => {
    prefiereMovimientoReducido.current = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches;
  }, []);

  useEffect(
    () => () => {
      if (temporizador.current !== null) {
        window.clearTimeout(temporizador.current);
      }
    },
    [],
  );

  useEffect(() => {
    if (pausado || total <= 1 || prefiereMovimientoReducido.current) return;

    const id = window.setInterval(() => {
      setPosicion((p) => (p >= total + 1 ? p : p + 1));
    }, 2000);

    return () => window.clearInterval(id);
  }, [pausado, total, interaccion]);

  // Tras mostrar un clon, volver a la posición real sin que se note el salto.
  useLayoutEffect(() => {
    if (!sinTransicion) return;
    const id = window.requestAnimationFrame(() => setSinTransicion(false));
    return () => window.cancelAnimationFrame(id);
  }, [sinTransicion, posicion]);

  // Con movimiento reducido no hay transitionend: hacer el reset por timer.
  useEffect(() => {
    if (!prefiereMovimientoReducido.current || total === 0) return;
    const enClon = posicion === 0 || posicion === total + 1 || (total === 1 && posicion !== 1);
    if (!enClon) return;

    const id = window.setTimeout(() => {
      setSinTransicion(true);
      setPosicion(posicion === 0 ? total : 1);
    }, 0);
    return () => window.clearTimeout(id);
  }, [posicion, total]);

  if (total === 0) {
    return null;
  }

  function avanzar(delta: number) {
    if (total <= 1) return;
    setPosicion((p) => {
      const destino = p + delta;
      if (destino < 0 || destino > total + 1) return p;
      return destino;
    });
    setArrastre(0);
    setInteraccion((n) => n + 1);
  }

  function irA(nuevoIndice: number) {
    if (total <= 1) return;
    const destino = ((nuevoIndice % total) + total) % total;

    if (indiceSeguro === total - 1 && destino === 0) {
      setPosicion(total + 1);
    } else if (indiceSeguro === 0 && destino === total - 1) {
      setPosicion(0);
    } else {
      setPosicion(destino + 1);
    }

    setArrastre(0);
    setInteraccion((n) => n + 1);
  }

  function alTerminarTransicion(e: React.TransitionEvent<HTMLDivElement>) {
    if (e.target !== e.currentTarget || e.propertyName !== 'transform') return;

    const enClon = posicion === total + 1 || posicion === 0 || (total === 1 && posicion !== 1);
    if (!enClon) return;

    setSinTransicion(true);
    setPosicion(posicion === 0 ? total : 1);
  }

  function alAgregar(producto: Producto) {
    if (!agregar(producto)) return;
    setAgregadoId(producto.id);
    if (temporizador.current !== null) {
      window.clearTimeout(temporizador.current);
    }
    temporizador.current = window.setTimeout(() => setAgregadoId(null), 1400);
  }

  function alIniciarToque(e: React.TouchEvent<HTMLElement>) {
    if (posicion === 0 || posicion === total + 1) return;
    const toque = e.touches[0];
    if (!toque) return;
    toqueInicio.current = { x: toque.clientX, y: toque.clientY };
    setArrastrando(true);
    setPausado(true);
  }

  function alMoverToque(e: React.TouchEvent<HTMLElement>) {
    const inicio = toqueInicio.current;
    const toque = e.touches[0];
    if (!inicio || !toque) return;

    const dx = toque.clientX - inicio.x;
    const dy = toque.clientY - inicio.y;
    if (Math.abs(dx) <= Math.abs(dy)) return;

    // Resistencia para que la card vecina aparezca sin salirse del contenedor.
    const desplazamiento = Math.max(-120, Math.min(120, dx * 0.7));
    setArrastre(desplazamiento);
  }

  function alTerminarToque(e: React.TouchEvent<HTMLElement>) {
    const inicio = toqueInicio.current;
    toqueInicio.current = null;
    setArrastrando(false);
    setPausado(false);
    if (!inicio) {
      setArrastre(0);
      return;
    }

    const toque = e.changedTouches[0];
    if (!toque) {
      setArrastre(0);
      return;
    }

    const dx = toque.clientX - inicio.x;
    const dy = toque.clientY - inicio.y;

    if (Math.abs(dx) >= 50 && Math.abs(dx) > Math.abs(dy)) {
      avanzar(dx < 0 ? 1 : -1);
    } else {
      setArrastre(0);
    }
  }

  return (
    <section
      className="ofertas"
      aria-label="Productos en oferta"
      onMouseEnter={() => setPausado(true)}
      onMouseLeave={() => setPausado(false)}
      onFocus={() => setPausado(true)}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setPausado(false);
        }
      }}
      onTouchStart={alIniciarToque}
      onTouchMove={alMoverToque}
      onTouchEnd={alTerminarToque}
      onTouchCancel={alTerminarToque}
    >
      <div className="ofertas__encabezado">
        <div>
          <p className="ofertas__eyebrow">Selección especial</p>
          <h2 className="ofertas__titulo">Ofertas</h2>
        </div>
        <div className="ofertas__controles">
          <button
            type="button"
            className="ofertas__control"
            onClick={() => avanzar(-1)}
            aria-label="Oferta anterior"
          >
            ‹
          </button>
          <span className="ofertas__contador" aria-live="polite">
            {indiceSeguro + 1} / {total}
          </span>
          <button
            type="button"
            className="ofertas__control"
            onClick={() => avanzar(1)}
            aria-label="Oferta siguiente"
          >
            ›
          </button>
        </div>
      </div>

      <div className="ofertas__viewport">
        <div
          className={[
            'ofertas__pista',
            arrastrando || sinTransicion ? 'ofertas__pista--arrastrando' : '',
          ]
            .filter(Boolean)
            .join(' ')}
          style={{
            transform: `translateX(calc(${-posicion * 100}% + ${arrastre}px))`,
          }}
          onTransitionEnd={alTerminarTransicion}
        >
          {slides.map((producto, pos) => {
            const activa = pos === posicion;
            return (
              <div className="oferta-slide" key={`${producto.id}-${pos}`} aria-hidden={!activa}>
                <article className="oferta-card">
                  <div className="oferta-card__imagen">
                    <span className="oferta-card__badge">Oferta</span>
                    <img
                      src={producto.image}
                      alt={producto.title}
                      loading="lazy"
                      width="320"
                      height="320"
                    />
                  </div>

                  <div className="oferta-card__cuerpo">
                    <p className="oferta-card__categoria">{producto.category}</p>
                    <h3 className="oferta-card__nombre">{producto.title}</h3>
                    <p className="oferta-card__descripcion">{producto.description}</p>

                    <div className="oferta-card__precios">
                      <span className="oferta-card__precio-anterior">
                        {formatearPrecio.format(producto.price)}
                      </span>
                      <strong className="oferta-card__precio-oferta">
                        {formatearPrecio.format(producto.precio_oferta ?? producto.price)}
                      </strong>
                    </div>

                    <button
                      type="button"
                      className="boton boton--primario oferta-card__agregar"
                      onClick={() => alAgregar(producto)}
                      disabled={producto.stock <= 0}
                      tabIndex={activa ? undefined : -1}
                      aria-label={`Agregar ${producto.title} al carrito`}
                    >
                      {producto.stock <= 0
                        ? 'Sin stock'
                        : agregadoId === producto.id
                          ? 'Agregado ✓'
                          : 'Agregar al carrito'}
                    </button>
                  </div>
                </article>
              </div>
            );
          })}
        </div>
      </div>

      <div className="ofertas__indicadores" aria-label="Indicadores de ofertas">
        {ofertas.map((item, i) => (
          <button
            key={item.id}
            type="button"
            className={[
              'ofertas__punto',
              i === indiceSeguro ? 'ofertas__punto--activo' : '',
            ]
              .filter(Boolean)
              .join(' ')}
            aria-label={`Ir a oferta ${i + 1}: ${item.title}`}
            aria-current={i === indiceSeguro ? 'true' : undefined}
            onClick={() => irA(i)}
          />
        ))}
      </div>
    </section>
  );
}

export default CarruselOfertas;
