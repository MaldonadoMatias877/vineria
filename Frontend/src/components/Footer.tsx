import { crearLinkWhatsapp, useNumeroWhatsapp } from '../whatsapp';
import './Footer.css';

const DIRECCION = '';
const HORARIOS = '';
const ZONA = 'Delivery y retiro. Coordinamos por WhatsApp.';

function Footer() {
  const numeroWhatsapp = useNumeroWhatsapp();
  const linkWhatsapp = crearLinkWhatsapp(
    'Hola, quisiera hacer una consulta.',
    numeroWhatsapp,
  );
  const anio = new Date().getFullYear();

  return (
    <footer className="footer">
      <div className="footer__contenido">
        <div className="footer__marca">
          <p className="footer__nombre">Vinería</p>
          <p className="footer__texto">Vinos, cervezas y bebidas para cada ocasión.</p>
        </div>

        <div className="footer__bloque">
          <p className="footer__titulo">Contacto</p>
          {linkWhatsapp ? (
            <a
              className="footer__link"
              href={linkWhatsapp}
              target="_blank"
              rel="noopener noreferrer"
            >
              WhatsApp
            </a>
          ) : (
            <p className="footer__texto">WhatsApp: próximamente</p>
          )}
          {DIRECCION && <p className="footer__texto">{DIRECCION}</p>}
        </div>

        <div className="footer__bloque">
          <p className="footer__titulo">Atención</p>
          {HORARIOS && <p className="footer__texto">{HORARIOS}</p>}
          <p className="footer__texto">{ZONA}</p>
        </div>
      </div>

      <p className="footer__copia">© {anio} Vinería</p>
    </footer>
  );
}

export default Footer;
