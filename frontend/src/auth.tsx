import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, guardarSesion, leerSesion, type Sesion, type Usuario } from "./api";

interface Auth {
  usuario: Usuario | null;
  iniciar: (correo: string, password: string) => Promise<Usuario>;
  establecer: (s: Sesion) => void;
  salir: () => void;
  tiene: (...roles: string[]) => boolean;
}

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(() => leerSesion()?.usuario ?? null);

  useEffect(() => {
    const sync = () => setUsuario(leerSesion()?.usuario ?? null);
    window.addEventListener("simulif:sesion", sync);
    return () => window.removeEventListener("simulif:sesion", sync);
  }, []);

  const valor: Auth = {
    usuario,
    async iniciar(correo, password) {
      const s = await api.post<Sesion>("/auth/login", { correo, password });
      guardarSesion(s);
      return s.usuario;
    },
    establecer: (s) => guardarSesion(s),
    salir: () => guardarSesion(null),
    tiene: (...roles) => !!usuario && roles.some((r) => usuario.roles.includes(r)),
  };
  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>;
}

export function useAuth(): Auth {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth fuera de AuthProvider");
  return ctx;
}

export function rutaInicio(u: Usuario): string {
  if (u.roles.includes("SOLICITANTE")) return "/mis-solicitudes";
  if (u.roles.includes("ADMIN")) return "/admin";
  if (u.roles.includes("JEFE")) return "/bandeja";
  return "/bandeja";
}
