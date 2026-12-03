import { useState, type FormEvent } from "react";
import { api, mensajeError } from "../api";
import type { Catalogos } from "../tipos";
import { Alerta, Boton, Campo, Card, Cargando, Insignia, Tabla, inputCls, useDatos } from "../components/ui";

interface UsuarioAdmin { id_usuario: number; correo: string; nombres: string; activo: boolean; roles: string[]; bloqueado_hasta: string | null }
interface Parametro { clave: string; valor: string; descripcion: string }

const ROLES = ["MESA_PARTES", "EVALUADOR", "INSPECTOR", "JEFE", "ADMIN"];

export default function Admin() {
  const usuarios = useDatos(() => api.get<UsuarioAdmin[]>("/admin/usuarios"));
  const params = useDatos(() => api.get<Parametro[]>("/admin/parametros"));
  const cat = useDatos(() => api.get<Catalogos>("/catalogos"));
  const [msg, setMsg] = useState<{ tipo: "error" | "exito"; texto: string } | null>(null);
  const [nuevo, setNuevo] = useState({ correo: "", nombres: "", password: "", roles: [] as string[] });
  const [editando, setEditando] = useState<Record<string, string>>({});

  const ejecutar = async (fn: () => Promise<unknown>, ok: string, recargar?: () => void) => {
    try { await fn(); setMsg({ tipo: "exito", texto: ok }); recargar?.(); } catch (e) { setMsg({ tipo: "error", texto: mensajeError(e) }); }
  };

  async function crear(e: FormEvent) {
    e.preventDefault();
    await ejecutar(() => api.post("/admin/usuarios", nuevo), "Usuario creado", usuarios.recargar);
    setNuevo({ correo: "", nombres: "", password: "", roles: [] });
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Administración</h1>
        <Boton variante="secundario" onClick={() => ejecutar(async () => {
          const r = await api.post<Record<string, number>>("/admin/tareas/plazos");
          setMsg({ tipo: "exito", texto: `Control de plazos: ${r.abandonados} abandonados, ${r.alertas} alertas, ${r.silencio_positivo} con silencio positivo` });
        }, "")}>Ejecutar control de plazos ahora</Boton>
      </div>
      {msg?.texto && <Alerta tipo={msg.tipo}>{msg.texto}</Alerta>}

      <Card titulo="Usuarios">
        {usuarios.cargando ? <Cargando /> : (
          <Tabla columnas={["Correo", "Nombre", "Roles", "Estado", ""]}>
            {usuarios.datos?.map((u) => (
              <tr key={u.id_usuario}>
                <td className="px-3 py-2">{u.correo}</td>
                <td className="px-3 py-2">{u.nombres}</td>
                <td className="px-3 py-2 text-xs">{u.roles.join(", ")}</td>
                <td className="px-3 py-2"><Insignia valor={u.activo ? "VIGENTE" : "DENEGADO"} texto={u.activo ? "Activo" : "Inactivo"} /></td>
                <td className="px-3 py-2 text-right">
                  <button className="text-xs text-blue-800 hover:underline"
                    onClick={() => ejecutar(() => api.patch(`/admin/usuarios/${u.id_usuario}`, { activo: !u.activo }), "Usuario actualizado", usuarios.recargar)}>
                    {u.activo ? "Desactivar" : "Activar / desbloquear"}
                  </button>
                </td>
              </tr>
            ))}
          </Tabla>
        )}
        <form onSubmit={crear} className="mt-5 grid gap-3 border-t border-slate-100 pt-5 sm:grid-cols-4">
          <Campo etiqueta="Correo"><input className={inputCls} type="email" required value={nuevo.correo} onChange={(e) => setNuevo({ ...nuevo, correo: e.target.value })} /></Campo>
          <Campo etiqueta="Nombre"><input className={inputCls} required value={nuevo.nombres} onChange={(e) => setNuevo({ ...nuevo, nombres: e.target.value })} /></Campo>
          <Campo etiqueta="Contraseña"><input className={inputCls} type="password" minLength={8} required value={nuevo.password} onChange={(e) => setNuevo({ ...nuevo, password: e.target.value })} /></Campo>
          <div className="text-sm">
            <span className="mb-1 block font-medium text-slate-700">Roles</span>
            <div className="flex flex-wrap gap-x-3 gap-y-1">
              {ROLES.map((r) => (
                <label key={r} className="flex items-center gap-1 text-xs">
                  <input type="checkbox" checked={nuevo.roles.includes(r)}
                    onChange={(e) => setNuevo({ ...nuevo, roles: e.target.checked ? [...nuevo.roles, r] : nuevo.roles.filter((x) => x !== r) })} />
                  {r}
                </label>
              ))}
            </div>
          </div>
          <div className="sm:col-span-4"><Boton type="submit" disabled={!nuevo.roles.length}>Crear usuario interno</Boton></div>
        </form>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card titulo="Parámetros (plazos y seguridad)">
          {params.cargando ? <Cargando /> : (
            <ul className="divide-y divide-slate-100">
              {params.datos?.map((p) => (
                <li key={p.clave} className="flex items-center justify-between gap-3 py-2 text-sm">
                  <span className="min-w-0"><span className="block font-mono text-xs">{p.clave}</span><span className="text-xs text-slate-500">{p.descripcion}</span></span>
                  <span className="flex items-center gap-2">
                    <input className={`${inputCls} w-24`} value={editando[p.clave] ?? p.valor} onChange={(e) => setEditando({ ...editando, [p.clave]: e.target.value })} />
                    <Boton variante="secundario" className="px-2 py-1 text-xs" disabled={editando[p.clave] === undefined || editando[p.clave] === p.valor}
                      onClick={() => ejecutar(() => api.put(`/admin/parametros/${p.clave}`, { valor: editando[p.clave] }), "Parámetro guardado", params.recargar)}>
                      Guardar
                    </Boton>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card titulo="Giros CIIU">
          <ul className="divide-y divide-slate-100">
            {cat.datos?.actividades.map((a) => (
              <li key={a.id_actividad} className="flex items-center justify-between gap-3 py-2 text-sm">
                <span>{a.codigo_ciiu} - {a.descripcion} <Insignia valor={a.riesgo_base} /></span>
                <button className="whitespace-nowrap text-xs text-blue-800 hover:underline"
                  onClick={() => ejecutar(() => api.patch(`/admin/actividades/${a.id_actividad}`, { activo: !a.activo }), "Giro actualizado", cat.recargar)}>
                  {a.activo ? "Desactivar" : "Activar"}
                </button>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}
