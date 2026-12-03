import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, mensajeError, type Sesion } from "../api";
import { useAuth } from "../auth";
import { Alerta, Boton, Campo, Card, inputCls } from "../components/ui";

interface Identidad {
  encontrado: boolean;
  valido: boolean;
  nombres: string | null;
  apellidos: string | null;
  razon_social: string | null;
  estado: string | null;
  condicion: string | null;
}

const repVacio = { dni: "", nombres: "", apellidos: "", cargo: "Gerente general", partida_registral: "", asiento: "", fecha_vigencia_poder: "" };

export default function Registro() {
  const { establecer } = useAuth();
  const navegar = useNavigate();
  const [tipo, setTipo] = useState<"NATURAL" | "JURIDICA">("NATURAL");
  const [documento, setDocumento] = useState("");
  const [identidad, setIdentidad] = useState<Identidad | null>(null);
  const [form, setForm] = useState({ correo: "", password: "", password2: "", telefono: "", direccion_contacto: "" });
  const [reps, setReps] = useState([{ ...repVacio }]);
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);

  const largo = tipo === "NATURAL" ? 8 : 11;

  async function consultar() {
    setError("");
    setIdentidad(null);
    try {
      const r = await api.get<Identidad>(`/consultas/identidad/${tipo === "NATURAL" ? "DNI" : "RUC"}/${documento}`);
      setIdentidad(r);
      if (!r.encontrado) setError(`No se encontró el documento en ${tipo === "NATURAL" ? "RENIEC" : "SUNAT"} (simulado).`);
      else if (!r.valido) setError(`El RUC figura como ${r.estado} / ${r.condicion}: debe estar ACTIVO y HABIDO.`);
    } catch (e) {
      setError(mensajeError(e));
    }
  }

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (form.password !== form.password2) return setError("Las contraseñas no coinciden");
    setCargando(true);
    setError("");
    try {
      const s = await api.post<Sesion>("/solicitantes", {
        tipo_persona: tipo,
        numero_documento: documento,
        correo: form.correo,
        password: form.password,
        telefono: form.telefono || null,
        direccion_contacto: form.direccion_contacto || null,
        representantes: tipo === "JURIDICA" ? reps.map((r) => ({ ...r, asiento: r.asiento || null })) : [],
      });
      establecer(s);
      navegar("/establecimientos");
    } catch (err) {
      setError(mensajeError(err));
    } finally {
      setCargando(false);
    }
  }

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });
  const setRep = (i: number, k: keyof typeof repVacio, v: string) =>
    setReps(reps.map((r, j) => (j === i ? { ...r, [k]: v } : r)));

  return (
    <div className="mx-auto max-w-3xl">
      <Card titulo="Crear cuenta de solicitante">
        <form onSubmit={enviar} className="space-y-5">
          <Alerta>{error}</Alerta>
          <div className="flex gap-2">
            {(["NATURAL", "JURIDICA"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => { setTipo(t); setIdentidad(null); setDocumento(""); }}
                className={`flex-1 rounded-lg border px-4 py-3 text-sm font-medium ${tipo === t ? "border-blue-800 bg-blue-50 text-blue-900" : "border-slate-300"}`}
              >
                {t === "NATURAL" ? "Persona natural (DNI)" : "Persona jurídica (RUC)"}
              </button>
            ))}
          </div>

          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Campo etiqueta={tipo === "NATURAL" ? "DNI" : "RUC"} ayuda={tipo === "NATURAL" ? "8 dígitos. Prueba: un DNI que termina en 000 no existe." : "11 dígitos, empieza en 10 o 20. Termina en 0 = BAJA, en 9 = NO HABIDO."}>
                <input className={inputCls} inputMode="numeric" maxLength={largo} value={documento}
                  onChange={(e) => { setDocumento(e.target.value.replace(/\D/g, "")); setIdentidad(null); }} />
              </Campo>
            </div>
            <Boton type="button" variante="secundario" disabled={documento.length !== largo} onClick={consultar} className="mb-[22px]">
              Consultar {tipo === "NATURAL" ? "RENIEC" : "SUNAT"}
            </Boton>
          </div>

          {identidad?.valido && (
            <Alerta tipo="exito">
              {identidad.razon_social ?? `${identidad.nombres} ${identidad.apellidos}`}
              {identidad.estado && ` · ${identidad.estado} / ${identidad.condicion}`}
            </Alerta>
          )}

          {identidad?.valido && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Campo etiqueta="Correo electrónico"><input className={inputCls} type="email" required value={form.correo} onChange={set("correo")} /></Campo>
                <Campo etiqueta="Teléfono"><input className={inputCls} value={form.telefono} onChange={set("telefono")} /></Campo>
                <Campo etiqueta="Contraseña" ayuda="Mínimo 8 caracteres"><input className={inputCls} type="password" required minLength={8} value={form.password} onChange={set("password")} /></Campo>
                <Campo etiqueta="Repetir contraseña"><input className={inputCls} type="password" required value={form.password2} onChange={set("password2")} /></Campo>
                <div className="sm:col-span-2">
                  <Campo etiqueta="Dirección de contacto"><input className={inputCls} value={form.direccion_contacto} onChange={set("direccion_contacto")} /></Campo>
                </div>
              </div>

              {tipo === "JURIDICA" && (
                <div className="space-y-3">
                  <h3 className="font-semibold text-slate-800">Representante(s) legal(es)</h3>
                  {reps.map((r, i) => (
                    <div key={i} className="grid gap-3 rounded-lg border border-slate-200 p-4 sm:grid-cols-3">
                      <Campo etiqueta="DNI"><input className={inputCls} required maxLength={8} value={r.dni} onChange={(e) => setRep(i, "dni", e.target.value.replace(/\D/g, ""))} /></Campo>
                      <Campo etiqueta="Nombres"><input className={inputCls} required value={r.nombres} onChange={(e) => setRep(i, "nombres", e.target.value)} /></Campo>
                      <Campo etiqueta="Apellidos"><input className={inputCls} required value={r.apellidos} onChange={(e) => setRep(i, "apellidos", e.target.value)} /></Campo>
                      <Campo etiqueta="Cargo"><input className={inputCls} required value={r.cargo} onChange={(e) => setRep(i, "cargo", e.target.value)} /></Campo>
                      <Campo etiqueta="Partida registral"><input className={inputCls} required value={r.partida_registral} onChange={(e) => setRep(i, "partida_registral", e.target.value)} /></Campo>
                      <Campo etiqueta="Fecha de vigencia de poder"><input className={inputCls} type="date" required value={r.fecha_vigencia_poder} onChange={(e) => setRep(i, "fecha_vigencia_poder", e.target.value)} /></Campo>
                    </div>
                  ))}
                  <Boton type="button" variante="secundario" onClick={() => setReps([...reps, { ...repVacio }])}>+ Agregar representante</Boton>
                </div>
              )}
              <Boton type="submit" cargando={cargando} className="w-full">Crear cuenta</Boton>
            </>
          )}
        </form>
      </Card>
    </div>
  );
}
