export interface Usuario {
  id: number;
  nombre: string;
  email: string;
  telefono: string;
  es_admin: boolean;
}

export interface SesionIniciada {
  usuario: Usuario;
}

export interface NuevoUsuario {
  nombre: string;
  email: string;
  telefono: string;
  password: string;
}

export interface DatosIngreso {
  email: string;
  password: string;
}

export interface EstadoRegistro {
  primer_usuario: boolean;
}
