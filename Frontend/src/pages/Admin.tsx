import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  actualizarProducto,
  crearProducto,
  eliminarProducto,
} from '../api/productos';
import type { ProductoActualizar, ProductoNuevo } from '../api/productos';
import { cambiarEstadoPedido, listarPedidos } from '../api/pedidos';
import type { NuevoEstadoPedido, PedidoVista } from '../api/pedidos';
import { useCatalogo } from '../catalogo/useCatalogo';
import { formatearPrecio } from '../formato';
import type { Producto } from '../types/producto';
import './Admin.css';

const CATEGORIAS = ['Vinos', 'Cervezas', 'Gaseosas', 'Jugos', 'Energizantes'] as const;
const ETIQUETAS_ESTADO: Record<PedidoVista['estado'], string> = {
  pendiente: 'Pendiente',
  confirmado: 'Confirmado',
  cancelado: 'Cancelado',
  expirado: 'Expirado',
};
const formatearFecha = new Intl.DateTimeFormat('es-AR', {
  dateStyle: 'short',
  timeStyle: 'short',
});

type StockValor = number | '';
type ProductoNuevoUI = Omit<ProductoNuevo, 'stock'> & { stock: StockValor };
type ProductoActualizarUI = Omit<ProductoActualizar, 'stock'> & { stock: StockValor };

const FORM_INICIAL: ProductoNuevoUI = {
  title: '',
  price: 0,
  description: '',
  category: 'Vinos',
  image: '/imagenes/',
  rating: { rate: 4.0, count: 0 },
  en_oferta: false,
  precio_oferta: null,
  stock: 0,
};

function Admin() {
  const {
    productos,
    cargando,
    error: errorCatalogo,
    refrescar,
    reemplazarProducto,
    quitarProducto,
  } = useCatalogo();
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [form, setForm] = useState<ProductoNuevoUI>(FORM_INICIAL);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [editandoId, setEditandoId] = useState<number | null>(null);
  const [edicion, setEdicion] = useState<ProductoActualizarUI>({
    price: 0,
    stock: 0,
    precio_oferta: null,
  });
  const [pedidos, setPedidos] = useState<PedidoVista[]>([]);
  const [cargandoPedidos, setCargandoPedidos] = useState(true);
  const [errorPedidos, setErrorPedidos] = useState<string | null>(null);
  const [procesandoPedidoId, setProcesandoPedidoId] = useState<number | null>(null);

  async function cargarPedidos() {
    setErrorPedidos(null);
    try {
      const datos = await listarPedidos();
      setPedidos(datos);
    } catch (fallo) {
      setErrorPedidos(
        fallo instanceof Error ? fallo.message : 'No se pudieron cargar los pedidos',
      );
    } finally {
      setCargandoPedidos(false);
    }
  }

  useEffect(() => {
    let vigente = true;

    listarPedidos()
      .then((datos) => {
        if (vigente) setPedidos(datos);
      })
      .catch((fallo: unknown) => {
        if (vigente) {
          setErrorPedidos(
            fallo instanceof Error ? fallo.message : 'No se pudieron cargar los pedidos',
          );
        }
      })
      .finally(() => {
        if (vigente) setCargandoPedidos(false);
      });

    return () => {
      vigente = false;
    };
  }, []);

  function actualizarCampo<K extends keyof ProductoNuevoUI>(
    campo: K,
    valor: ProductoNuevoUI[K],
  ) {
    setForm((actual) => ({ ...actual, [campo]: valor }));
  }

  async function alCrear(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setError(null);
    setMensaje(null);

    const stock = form.stock;
    if (typeof stock !== 'number' || !Number.isInteger(stock) || stock <= 0) {
      setError('Ingresá un stock mayor que 0 para crear el producto.');
      return;
    }

    setGuardando(true);

    try {
      const creado = await crearProducto(
        {
          ...form,
          stock,
          title: form.title.trim(),
          description: form.description.trim(),
          category: form.category.trim(),
          image: form.image.trim(),
          price: Number(form.price),
          precio_oferta:
            form.en_oferta && form.precio_oferta != null && form.precio_oferta !== 0
              ? Number(form.precio_oferta)
              : null,
        },
      );
      reemplazarProducto(creado);
      setForm(FORM_INICIAL);
      setMensaje(`Producto "${creado.title}" creado correctamente.`);
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo crear el producto');
    } finally {
      setGuardando(false);
    }
  }

  function comenzarEdicion(producto: Producto) {
    setError(null);
    setMensaje(null);
    setEditandoId(producto.id);
    setEdicion({
      price: producto.price,
      stock: producto.stock,
      precio_oferta: producto.en_oferta ? producto.precio_oferta ?? 0 : null,
    });
  }

  function cancelarEdicion() {
    setEditandoId(null);
    setEdicion({ price: 0, stock: 0, precio_oferta: null });
  }

  async function guardarEdicion(producto: Producto) {
    if (!Number.isFinite(edicion.price) || edicion.price <= 0) {
      setError('Ingresá un precio válido (mayor que 0).');
      return;
    }
    const stock = edicion.stock === '' ? 0 : edicion.stock;
    if (!Number.isInteger(stock) || stock < 0) {
      setError('Ingresá un stock válido (entero mayor o igual a 0).');
      return;
    }
    if (
      producto.en_oferta &&
      (edicion.precio_oferta == null ||
        !Number.isFinite(edicion.precio_oferta) ||
        edicion.precio_oferta <= 0)
    ) {
      setError('Ingresá un precio de oferta válido (mayor que 0).');
      return;
    }
    if (
      producto.en_oferta &&
      edicion.precio_oferta != null &&
      edicion.precio_oferta >= edicion.price
    ) {
      setError('El precio de oferta debe ser menor que el precio normal.');
      return;
    }

    setError(null);
    setMensaje(null);
    try {
      const actualizado = await actualizarProducto(producto.id, {
        price: edicion.price,
        stock,
        precio_oferta: producto.en_oferta ? edicion.precio_oferta : null,
      });
      reemplazarProducto(actualizado);
      setMensaje(`Producto "${producto.title}" actualizado correctamente.`);
      cancelarEdicion();
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo actualizar el producto');
    }
  }

  async function alEliminar(producto: Producto) {
    const confirmado = window.confirm(
      `¿Eliminar "${producto.title}" del catálogo? (borrado lógico)`,
    );
    if (!confirmado) return;

    setError(null);
    setMensaje(null);
    try {
      await eliminarProducto(producto.id);
      quitarProducto(producto.id);
      setMensaje(`Producto "${producto.title}" eliminado del catálogo.`);
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo eliminar el producto');
    }
  }

  async function alCambiarEstadoPedido(pedido: PedidoVista, estado: NuevoEstadoPedido) {
    const confirmado = window.confirm(
      estado === 'cancelado'
        ? `¿Cancelar el pedido ${pedido.codigo} y devolver el stock?`
        : `¿Confirmar el pedido ${pedido.codigo}?`,
    );
    if (!confirmado) return;

    setErrorPedidos(null);
    setProcesandoPedidoId(pedido.id);
    try {
      const actualizado = await cambiarEstadoPedido(pedido.id, estado);
      setPedidos((actual) =>
        actual.map((item) => (item.id === actualizado.id ? actualizado : item)),
      );
      setMensaje(
        estado === 'cancelado'
          ? `Pedido ${pedido.codigo} cancelado. El stock fue devuelto.`
          : `Pedido ${pedido.codigo} confirmado.`,
      );
      if (estado === 'cancelado') void refrescar();
    } catch (fallo) {
      setErrorPedidos(
        fallo instanceof Error ? fallo.message : 'No se pudo actualizar el pedido',
      );
    } finally {
      setProcesandoPedidoId(null);
    }
  }

  return (
    <main className="admin">
      <div className="admin__barra">
        <div>
          <p className="admin__eyebrow">Panel</p>
          <h1 className="admin__titulo">Administrar productos</h1>
        </div>
        <Link to="/" className="boton boton--secundario">
          Volver a la tienda
        </Link>
      </div>

      {mensaje && <p className="admin__mensaje admin__mensaje--ok">{mensaje}</p>}
      {error && <p className="admin__mensaje admin__mensaje--error" role="alert">{error}</p>}
      {errorCatalogo && (
        <p className="admin__mensaje admin__mensaje--error" role="alert">
          {errorCatalogo}
        </p>
      )}

      <section className="admin__panel" aria-labelledby="crear-producto">
        <h2 id="crear-producto" className="admin__subtitulo">Nuevo producto</h2>
        <form className="admin__form" onSubmit={alCrear}>
          <label className="campo">
            <span>Nombre</span>
            <input
              value={form.title}
              onChange={(e) => actualizarCampo('title', e.target.value)}
              required
              maxLength={120}
            />
          </label>

          <label className="campo">
            <span>Categoría</span>
            <select
              value={form.category}
              onChange={(e) => actualizarCampo('category', e.target.value)}
            >
              {CATEGORIAS.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
          </label>

          <label className="campo">
            <span>Precio (ARS)</span>
            <input
              type="number"
              min={1}
              step="0.01"
              value={form.price || ''}
              onChange={(e) => actualizarCampo('price', Number(e.target.value))}
              required
            />
          </label>

          <label className="campo">
            <span>Imagen (ruta)</span>
            <input
              value={form.image}
              onChange={(e) => actualizarCampo('image', e.target.value)}
              placeholder="/imagenes/ejemplo.webp"
              required
              maxLength={255}
            />
          </label>

          <label className="campo campo--full">
            <span>Descripción</span>
            <textarea
              value={form.description}
              onChange={(e) => actualizarCampo('description', e.target.value)}
              required
              rows={3}
            />
          </label>

          <label className="campo">
            <span>Stock</span>
            <input
              type="number"
              min={0}
              step="1"
              value={form.stock}
              placeholder="Ej: 10"
              onFocus={() => {
                if (form.stock === 0) actualizarCampo('stock', '');
              }}
              onChange={(e) =>
                actualizarCampo(
                  'stock',
                  e.target.value === '' ? '' : Number(e.target.value),
                )
              }
            />
          </label>

          <label className="campo">
            <span>Rating (0-5)</span>
            <input
              type="number"
              min={0}
              max={5}
              step="0.1"
              value={form.rating.rate}
              onChange={(e) =>
                actualizarCampo('rating', { ...form.rating, rate: Number(e.target.value) })
              }
            />
          </label>

          <label className="campo">
            <span>Cantidad de reseñas</span>
            <input
              type="number"
              min={0}
              step="1"
              value={form.rating.count}
              onChange={(e) =>
                actualizarCampo('rating', { ...form.rating, count: Number(e.target.value) })
              }
            />
          </label>

          <label className="campo campo--check">
            <input
              type="checkbox"
              checked={form.en_oferta}
              onChange={(e) => actualizarCampo('en_oferta', e.target.checked)}
            />
            <span>En oferta</span>
          </label>

          <label className="campo">
            <span>Precio oferta (ARS)</span>
            <input
              type="number"
              min={0}
              step="0.01"
              value={form.precio_oferta ?? ''}
              onChange={(e) =>
                actualizarCampo(
                  'precio_oferta',
                  e.target.value === '' ? null : Number(e.target.value),
                )
              }
              disabled={!form.en_oferta}
            />
          </label>

          <div className="admin__form-acciones">
            <button type="submit" className="boton boton--primario" disabled={guardando}>
              {guardando ? 'Guardando…' : 'Crear producto'}
            </button>
          </div>
        </form>
      </section>

      <section className="admin__panel" aria-labelledby="listado-productos">
        <h2 id="listado-productos" className="admin__subtitulo">Productos activos</h2>
        {cargando ? (
          <p className="estado">Cargando productos…</p>
        ) : productos.length === 0 ? (
          <p className="estado">No hay productos activos.</p>
        ) : (
          <div className="admin__tabla-wrap">
            <table className="admin__tabla">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Producto</th>
                  <th>Categoría</th>
                  <th>Precio</th>
                  <th>Oferta</th>
                  <th>Stock</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {productos.map((producto) => (
                  <tr key={producto.id}>
                    <td>{producto.id}</td>
                    <td>
                      <div className="admin__producto">
                        <img src={producto.image} alt="" className="admin__thumb" />
                        <span>{producto.title}</span>
                      </div>
                    </td>
                    <td>{producto.category}</td>
                    <td>
                      {editandoId === producto.id ? (
                        <input
                          className="admin__editar-input"
                          type="number"
                          min={1}
                          step="0.01"
                          value={edicion.price}
                          onChange={(e) =>
                            setEdicion((actual) => ({
                              ...actual,
                              price: Number(e.target.value),
                            }))
                          }
                          aria-label={`Precio de ${producto.title}`}
                        />
                      ) : (
                        formatearPrecio.format(producto.price)
                      )}
                    </td>
                    <td>
                      {editandoId === producto.id && producto.en_oferta ? (
                        <input
                          className="admin__editar-input"
                          type="number"
                          min={1}
                          step="0.01"
                          value={edicion.precio_oferta ?? ''}
                          onChange={(e) =>
                            setEdicion((actual) => ({
                              ...actual,
                              precio_oferta:
                                e.target.value === '' ? null : Number(e.target.value),
                            }))
                          }
                          aria-label={`Precio de oferta de ${producto.title}`}
                        />
                      ) : producto.en_oferta && producto.precio_oferta != null ? (
                        formatearPrecio.format(producto.precio_oferta)
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>
                      {editandoId === producto.id ? (
                        <input
                          className="admin__editar-input admin__editar-input--stock"
                          type="number"
                          min={0}
                          step="1"
                          value={edicion.stock}
                          onFocus={() => {
                            if (edicion.stock === 0) {
                              setEdicion((actual) => ({ ...actual, stock: '' }));
                            }
                          }}
                          onChange={(e) =>
                            setEdicion((actual) => ({
                              ...actual,
                              stock:
                                e.target.value === '' ? '' : Number(e.target.value),
                            }))
                          }
                          aria-label={`Stock de ${producto.title}`}
                        />
                      ) : (
                        producto.stock
                      )}
                    </td>
                    <td>
                      <span className="admin__acciones-tabla">
                        {editandoId === producto.id ? (
                          <>
                            <button
                              type="button"
                              className="admin__guardar"
                              onClick={() => void guardarEdicion(producto)}
                            >
                              Guardar
                            </button>
                            <button
                              type="button"
                              className="admin__cancelar"
                              onClick={cancelarEdicion}
                            >
                              Cancelar
                            </button>
                          </>
                        ) : (
                          <>
                            <button
                              type="button"
                              className="admin__editar"
                              onClick={() => comenzarEdicion(producto)}
                            >
                              Editar
                            </button>
                            <button
                              type="button"
                              className="admin__eliminar"
                              onClick={() => void alEliminar(producto)}
                            >
                              Eliminar
                            </button>
                          </>
                        )}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="admin__panel" aria-labelledby="listado-pedidos">
        <div className="admin__cabecera-seccion">
          <h2 id="listado-pedidos" className="admin__subtitulo">Pedidos</h2>
          <button
            type="button"
            className="admin__editar"
            onClick={() => void cargarPedidos()}
          >
            Actualizar
          </button>
        </div>

        {errorPedidos && (
          <p className="admin__mensaje admin__mensaje--error" role="alert">
            {errorPedidos}
          </p>
        )}

        {cargandoPedidos ? (
          <p className="estado">Cargando pedidos…</p>
        ) : pedidos.length === 0 ? (
          <p className="estado">Todavía no hay pedidos.</p>
        ) : (
          <div className="admin__tabla-wrap">
            <table className="admin__tabla">
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Fecha</th>
                  <th>Detalle</th>
                  <th>Total</th>
                  <th>Estado</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {pedidos.map((pedido) => (
                  <tr key={pedido.id}>
                    <td>{pedido.codigo}</td>
                    <td>{formatearFecha.format(new Date(pedido.creado_en))}</td>
                    <td>
                      <ul className="admin__pedido-items">
                        {pedido.items.map((item) => (
                          <li key={item.producto_id}>
                            {item.cantidad} × {item.titulo} — {formatearPrecio.format(item.subtotal)}
                          </li>
                        ))}
                      </ul>
                      <details className="admin__pedido-mensaje">
                        <summary>Ver mensaje de WhatsApp</summary>
                        <pre>{pedido.whatsapp_texto}</pre>
                      </details>
                    </td>
                    <td>{formatearPrecio.format(pedido.total)}</td>
                    <td>
                      <span className={`admin__estado admin__estado--${pedido.estado}`}>
                        {ETIQUETAS_ESTADO[pedido.estado]}
                      </span>
                    </td>
                    <td>
                      {pedido.estado === 'pendiente' ? (
                        <span className="admin__acciones-tabla">
                          <button
                            type="button"
                            className="admin__guardar"
                            disabled={procesandoPedidoId === pedido.id}
                            onClick={() => void alCambiarEstadoPedido(pedido, 'confirmado')}
                          >
                            Confirmar
                          </button>
                          <button
                            type="button"
                            className="admin__eliminar"
                            disabled={procesandoPedidoId === pedido.id}
                            onClick={() => void alCambiarEstadoPedido(pedido, 'cancelado')}
                          >
                            Cancelar
                          </button>
                        </span>
                      ) : (
                        '—'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}

export default Admin;
