import { useEffect, useRef, useState } from 'react';
import { useCarrito } from '../carrito/useCarrito';
import { formatearPrecio, precioEfectivo } from '../formato';
import type { Producto } from '../types/producto';
import { crearLinkWhatsapp, useNumeroWhatsapp } from '../whatsapp';
import './ProductCard.css';

interface ProductCardProps {
  producto: Producto;
}

function ProductCard({ producto }: ProductCardProps) {
  const { agregar } = useCarrito();
  const numeroWhatsapp = useNumeroWhatsapp();
  const [agregado, setAgregado] = useState(false);
  const temporizador = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (temporizador.current !== null) {
        window.clearTimeout(temporizador.current);
      }
    },
    [],
  );

  function alAgregar() {
    if (!agregar(producto)) return;
    setAgregado(true);

    if (temporizador.current !== null) {
      window.clearTimeout(temporizador.current);
    }
    temporizador.current = window.setTimeout(() => setAgregado(false), 1400);
  }

  const linkConsulta = crearLinkWhatsapp(
    `Hola, quisiera consultar por: ${producto.title} (${formatearPrecio.format(
      precioEfectivo(producto),
    )}).`,
    numeroWhatsapp,
  );

  return (
    <article className="producto">
      <div className="producto__imagen">
        {producto.en_oferta && producto.precio_oferta != null && (
          <span className="producto__badge">Oferta</span>
        )}
        <img
          src={producto.image}
          alt={producto.title}
          loading="lazy"
          decoding="async"
          width="200"
          height="200"
        />
      </div>

      <div className="producto__cuerpo">
        <span className="producto__categoria">{producto.category}</span>
        <h3 className="producto__titulo">{producto.title}</h3>
        <p className="producto__descripcion">{producto.description}</p>
      </div>

      <footer className="producto__pie">
        <div className="producto__detalle">
          <div className="producto__precios">
            {producto.en_oferta && producto.precio_oferta != null && (
              <span className="producto__precio-anterior">
                {formatearPrecio.format(producto.price)}
              </span>
            )}
            <strong className="producto__precio">
              {formatearPrecio.format(precioEfectivo(producto))}
            </strong>
          </div>
          <span className="producto__valoracion">
            <span aria-hidden="true">★</span> {producto.rating.rate.toFixed(1)}
            <span className="producto__valoracion-conteo">
              ({producto.rating.count})
            </span>
          </span>
        </div>

        <div className="producto__acciones">
          <button
            type="button"
            className="boton boton--primario producto__agregar"
            onClick={alAgregar}
            disabled={producto.stock <= 0}
            aria-label={`Agregar ${producto.title} al carrito`}
          >
            {producto.stock <= 0 ? 'Sin stock' : agregado ? 'Agregado ✓' : 'Agregar'}
          </button>
          {linkConsulta && (
            <a
              className="boton boton--secundario producto__consultar"
              href={linkConsulta}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Consultar por ${producto.title} en WhatsApp`}
            >
              Consultar
            </a>
          )}
        </div>
      </footer>
    </article>
  );
}

export default ProductCard;
