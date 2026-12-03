import { useEffect, useState, type FormEvent } from "react";
import { api, mensajeError } from "../api";
import type { Catalogos } from "../tipos";
import { Alerta, Boton, Campo, Card, Cargando, Insignia, Tabla, Vacio, inputCls, useDatos } from "../components/ui";

interface Establecimiento {
  id_establecimiento: number;
  nombre_comercial: string;
  direccion: string;
  zona: string;
  giro: string;
  area_m2: number;
  aforo: number;
  nivel_riesgo_calculado: string;
}

interface Riesgo {
  nivel: string;
  tipo_itse: string;
  detalle: { giro: string; area: string; aforo: string };
}

const vacio = {
  nombre_comercial: "", direccion: "", referencia: "", codigo_catastral: "", id_zona: "", id_actividad: "",
  area_m2: "", aforo: "", numero_pisos: "1", tiene_sotano: false, es_patrimonio_cultural: false,
};

export default function Establecimientos() {
  const lista = useDatos(() => api.get<Establecimiento[]>("/establecimientos"));
  const cat = useDatos(() => api.get<Catalogos>("/catalogos"));
  const [mostrar, setMostrar] = useState(false);
  const [form, setForm] = useState({ ...vacio });
  const [riesgo, setRiesgo] = useState<Riesgo | null>(null);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [cargando, setCargando] = useState(false);

  // Vista previa del nivel de riesgo mientras se llenan giro, área y aforo (CUS-03 paso 4)
  useEffect(() => {
    if (!form.id_actividad || !(Number(form.area_m2) > 0) || !(Number(form.aforo) >= 1)) { setRiesgo(null); return; }
    const t = setTimeout(() => {
      api.post<Riesgo>("/establecimientos/riesgo", {
        id_actividad: Number(form.id_actividad), area_m2: Number(form.area_m2), aforo: Number(form.aforo),
      }).then(setRiesgo).catch(() => setRiesgo(null));
    }, 300);
    return () => clearTimeout(t);
  }, [form.id_actividad, form.area_m2, form.aforo]);

  async function guardar(e: FormEvent) {
    e.preventDefault();
    setCargando(true);
    setError("");
    try {
      await api.post("/establecimientos", {
        ...form,
        id_zona: Number(form.id_zona), id_actividad: Number(form.id_actividad), area_m2: Number(form.area_m2),
        aforo: Number(form.aforo), numero_pisos: Number(form.numero_pisos),
        referencia: form.referencia || null, codigo_catastral: form.codigo_catastral || null,
      });
      setForm({ ...vacio });
      setMostrar(false);
      setOk("Establecimiento registrado. Ya puede iniciar su solicitud de licencia en «Mis trámites».");
      lista.recargar();
    } catch (err) {
      setError(mensajeError(err));
    } finally {
      setCargando(false);
    }
  }

  const set = (k: keyof typeof vacio) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Mis establecimientos</h1>
        {!mostrar && <Boton onClick={() => { setMostrar(true); setOk(""); }}>+ Registrar establecimiento</Boton>}
      </div>
      <Alerta tipo="exito">{ok}</Alerta>

      {mostrar && (
        <Card titulo="Nuevo establecimiento">
          <form onSubmit={guardar} className="space-y-4">
            <Alerta>{error}</Alerta>
            <div className="grid gap-4 sm:grid-cols-2">
              <Campo etiqueta="Nombre comercial"><input className={inputCls} required value={form.nombre_comercial} onChange={set("nombre_comercial")} /></Campo>
              <Campo etiqueta="Dirección del local"><input className={inputCls} required minLength={5} value={form.direccion} onChange={set("direccion")} /></Campo>
              <Campo etiqueta="Referencia"><input className={inputCls} value={form.referencia} onChange={set("referencia")} /></Campo>
              <Campo etiqueta="Código catastral"><input className={inputCls} value={form.codigo_catastral} onChange={set("codigo_catastral")} /></Campo>
              <Campo etiqueta="Zonificación del predio">
                <select className={inputCls} required value={form.id_zona} onChange={set("id_zona")}>
                  <option value="">Seleccione…</option>
                  {cat.datos?.zonas.map((z) => <option key={z.id_zona} value={z.id_zona}>{z.codigo} - {z.descripcion}</option>)}
                </select>
              </Campo>
              <Campo etiqueta="Giro (CIIU)">
                <select className={inputCls} required value={form.id_actividad} onChange={set("id_actividad")}>
                  <option value="">Seleccione…</option>
                  {cat.datos?.actividades.filter((a) => a.activo).map((a) => (
                    <option key={a.id_actividad} value={a.id_actividad}>{a.codigo_ciiu} - {a.descripcion}</option>
                  ))}
                </select>
              </Campo>
              <Campo etiqueta="Área ocupada (m²)" ayuda="Mayor que 0 y hasta 50 000">
                <input className={inputCls} type="number" step="0.01" min="0.01" max="50000" required value={form.area_m2} onChange={set("area_m2")} />
              </Campo>
              <Campo etiqueta="Aforo (personas)"><input className={inputCls} type="number" min="1" required value={form.aforo} onChange={set("aforo")} /></Campo>
              <Campo etiqueta="Número de pisos"><input className={inputCls} type="number" min="1" required value={form.numero_pisos} onChange={set("numero_pisos")} /></Campo>
              <div className="flex flex-col justify-end gap-2 text-sm">
                <label className="flex items-center gap-2"><input type="checkbox" checked={form.tiene_sotano} onChange={set("tiene_sotano")} /> Funciona en sótano</label>
                <label className="flex items-center gap-2"><input type="checkbox" checked={form.es_patrimonio_cultural} onChange={set("es_patrimonio_cultural")} /> Inmueble declarado patrimonio cultural</label>
              </div>
            </div>
            {riesgo && (
              <Alerta tipo={riesgo.tipo_itse === "PREVIA" ? "aviso" : "info"}>
                <p className="font-medium">Nivel de riesgo calculado: {riesgo.nivel.replace("_", " ")} · ITSE {riesgo.tipo_itse.toLowerCase()}</p>
                <p className="text-xs">
                  Es el máximo entre el riesgo del giro ({riesgo.detalle.giro}), del área ({riesgo.detalle.area}) y del aforo ({riesgo.detalle.aforo}).
                  {riesgo.tipo_itse === "PREVIA" ? " Requiere inspección antes de otorgar la licencia." : " La inspección se realiza después de emitir la licencia."}
                </p>
              </Alerta>
            )}
            <div className="flex gap-2">
              <Boton type="submit" cargando={cargando}>Guardar</Boton>
              <Boton type="button" variante="secundario" onClick={() => setMostrar(false)}>Cancelar</Boton>
            </div>
          </form>
        </Card>
      )}

      <Card>
        {lista.cargando ? <Cargando /> : lista.error ? <Alerta>{lista.error}</Alerta> : !lista.datos?.length ? (
          <Vacio>Aún no registra establecimientos.</Vacio>
        ) : (
          <Tabla columnas={["Nombre comercial", "Dirección", "Giro", "Zona", "Área / aforo", "Riesgo"]}>
            {lista.datos.map((x) => (
              <tr key={x.id_establecimiento}>
                <td className="px-3 py-2 font-medium">{x.nombre_comercial}</td>
                <td className="px-3 py-2">{x.direccion}</td>
                <td className="px-3 py-2">{x.giro}</td>
                <td className="px-3 py-2">{x.zona}</td>
                <td className="px-3 py-2">{x.area_m2} m² · {x.aforo}</td>
                <td className="px-3 py-2"><Insignia valor={x.nivel_riesgo_calculado} /></td>
              </tr>
            ))}
          </Tabla>
        )}
      </Card>
    </div>
  );
}
