import { useState } from 'react';
import { useCarrito } from '../carrito/useCarrito';
import { useCatalogo } from '../catalogo/useCatalogo';
import { crearPedido } from '../api/pedidos';
import { formatearPrecio, precioEfectivo } from '../formato';
import type { Usuario } from '../types/usuario';
import { crearLinkWhatsapp, useNumeroWhatsapp } from '../whatsapp';
import './CarritoResumen.css';

interface CarritoResumenProps {
  usuario: Usuario | null;
}

function CarritoResumen({ usuario }: CarritoResumenProps) {
  const { items, cantidadTotal, total, cambiarCantidad, quitar, vaciar } =
    useCarrito();
  const { refrescar } = useCatalogo();
  const numeroWhatsapp = useNumeroWhatsapp();
  const [finalizando, setFinalizando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function finalizarPedido() {
    setError(null);
    setFinalizando(true);
    try {
      const pedido = await crearPedido(
        items.map(({ producto, cantidad }) => ({
          producto_id: producto.id,
          cantidad,
        })),
        usuario?.nombre,
      );
      const link = crearLinkWhatsapp(pedido.whatsapp_texto, numeroWhatsapp);
      if (!link) {
        throw new Error('No se pudo armar el enlace de WhatsApp');
      }
      vaciar();
      void refrescar();
      window.open(link, '_blank', 'noopener,noreferrer');
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo crear el pedido');
    } finally {
      setFinalizando(false);
    }
  }

  if (items.length === 0) {
    return (
      <section className="carrito" aria-label="Carrito de compras">
        <h3 className="carrito__titulo">Tu pedido</h3>
        <p className="carrito__vacio">
          Tu carrito está vacío. Agregá productos para armar tu pedido.
        </p>
      </section>
    );
  }

  const linkConsulta = crearLinkWhatsapp(
    'Hola, quisiera hacer una consulta.',
    numeroWhatsapp,
  );

  return (
    <section className="carrito" aria-label="Carrito de compras">
      <div className="carrito__cabecera">
        <h3 className="carrito__titulo">
          Tu pedido
          <span className="carrito__conteo">{cantidadTotal}</span>
        </h3>
        <button type="button" className="carrito__vaciar" onClick={vaciar}>
          Vaciar
        </button>
      </div>

      <ul className="carrito__lista">
        {items.map(({ producto, cantidad }) => (
          <li className="carrito__item" key={producto.id}>
            <div className="carrito__detalle">
              <span className="carrito__nombre">{producto.title}</span>
              <span className="carrito__precio">
                {formatearPrecio.format(precioEfectivo(producto) * cantidad)}
              </span>
            </div>

            <div className="carrito__controles">
              <button
                type="button"
                className="carrito__cantidad"
                onClick={() => cambiarCantidad(producto.id, cantidad - 1)}
                aria-label={`Quitar una unidad de ${producto.title}`}
              >
                −
              </button>
              <span className="carrito__unidades">{cantidad}</span>
              <button
                type="button"
                className="carrito__cantidad"
                onClick={() => cambiarCantidad(producto.id, cantidad + 1)}
                disabled={cantidad >= producto.stock}
                aria-label={`Agregar una unidad de ${producto.title}`}
              >
                +
              </button>
              <button
                type="button"
                className="carrito__quitar"
                onClick={() => quitar(producto.id)}
                aria-label={`Quitar ${producto.title} del carrito`}
              >
                ×
              </button>
            </div>
          </li>
        ))}
      </ul>

      <div className="carrito__total">
        <span>Total</span>
        <strong>{formatearPrecio.format(total)}</strong>
      </div>

      {error && (
        <p className="carrito__error" role="alert">
          {error}
        </p>
      )}

      {linkConsulta ? (
        <button
          type="button"
          className="boton boton--primario carrito__finalizar"
          onClick={() => void finalizarPedido()}
          disabled={finalizando}
        >
          {finalizando ? 'Creando pedido…' : 'Finalizar pedido por WhatsApp'}
        </button>
      ) : (
        <p className="carrito__aviso">
          La compra por WhatsApp estará disponible cuando se configure el
          número de la tienda.
        </p>
      )}
    </section>
  );
}

export default CarritoResumen;
