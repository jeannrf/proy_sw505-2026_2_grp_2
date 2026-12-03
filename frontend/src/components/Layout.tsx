import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";

const ETIQUETA_ROL: Record<string, string> = {
  SOLICITANTE: "Solicitante",
  MESA_PARTES: "Mesa de partes",
  EVALUADOR: "Evaluador",
  INSPECTOR: "Inspector",
  JEFE: "Jefe de licencias",
  ADMIN: "Administrador",
};

export default function Layout() {
  const { usuario, tiene, salir } = useAuth();
  const navegar = useNavigate();

  const enlaces: { a: string; texto: string; visible: boolean }[] = [
    { a: "/mis-solicitudes", texto: "Mis trámites", visible: tiene("SOLICITANTE") },
    { a: "/establecimientos", texto: "Mis establecimientos", visible: tiene("SOLICITANTE") },
    { a: "/bandeja", texto: "Bandeja", visible: tiene("MESA_PARTES", "EVALUADOR", "INSPECTOR", "JEFE", "ADMIN") },
    { a: "/panel", texto: "Indicadores", visible: tiene("JEFE", "ADMIN") },
    { a: "/admin", texto: "Administración", visible: tiene("ADMIN") },
    { a: "/consulta", texto: "Consulta pública", visible: true },
  ];

  return (
    <div className="flex min-h-screen flex-col">
      <header className="bg-[#1e3a5f] text-white shadow">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <NavLink to="/" className="flex items-center gap-3">
            <span className="grid h-9 w-9 place-items-center rounded-lg bg-white/15 text-lg font-bold">L</span>
            <span>
              <span className="block text-base font-semibold leading-tight">SiMuLiF</span>
              <span className="block text-xs text-blue-100">Licencias de funcionamiento</span>
            </span>
          </NavLink>
          <nav className="flex flex-wrap items-center gap-1 text-sm">
            {enlaces.filter((e) => e.visible).map((e) => (
              <NavLink
                key={e.a}
                to={e.a}
                className={({ isActive }) => `rounded-md px-3 py-1.5 ${isActive ? "bg-white/20" : "hover:bg-white/10"}`}
              >
                {e.texto}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-3 text-sm">
            {usuario ? (
              <>
                <span className="hidden text-right sm:block">
                  <span className="block leading-tight">{usuario.nombres}</span>
                  <span className="block text-xs text-blue-100">
                    {usuario.roles.map((r) => ETIQUETA_ROL[r] ?? r).join(", ")}
                  </span>
                </span>
                <button
                  onClick={() => { salir(); navegar("/login"); }}
                  className="rounded-md border border-white/30 px-3 py-1.5 hover:bg-white/10"
                >
                  Salir
                </button>
              </>
            ) : (
              <>
                <NavLink to="/login" className="rounded-md px-3 py-1.5 hover:bg-white/10">Ingresar</NavLink>
                <NavLink to="/registro" className="rounded-md bg-white px-3 py-1.5 font-medium text-[#1e3a5f]">
                  Crear cuenta
                </NavLink>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 bg-white py-4 text-center text-xs text-slate-500">
        SiMuLiF · SW505 Construcción de Software I · 2026-2 · Grupo 2 · Proyecto académico (datos simulados)
      </footer>
    </div>
  );
}
