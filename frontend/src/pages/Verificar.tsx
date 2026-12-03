import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { Alerta, Cargando, Card, Dato, Insignia, fecha, useDatos } from "../components/ui";

interface LicenciaPublica {
  numero_licencia: string;
  estado: string;
  vigente: boolean;
  titular: string;
  nombre_comercial: string;
  direccion: string;
  giro: string;
  nivel_riesgo: string;
  fecha_emision: string;
  tipo_vigencia: string;
  fecha_fin_vigencia: string | null;
}

export default function Verificar() {
  const { codigo = "" } = useParams();
  const { datos, error, cargando } = useDatos(() => api.get<LicenciaPublica>(`/publico/licencias/${encodeURIComponent(codigo)}`), [codigo]);

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <h1 className="text-2xl font-semibold">Verificación de licencia</h1>
      {cargando && <Cargando />}
      {error && <Alerta>{error}</Alerta>}
      {datos && (
        <Card>
          <div className={`mb-5 rounded-lg p-4 text-center ${datos.vigente ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`}>
            <p className="text-3xl">{datos.vigente ? "✓" : "✗"}</p>
            <p className="text-lg font-semibold">{datos.vigente ? "Licencia auténtica y VIGENTE" : `Licencia ${datos.estado}`}</p>
            <p className="text-sm">{datos.numero_licencia}</p>
          </div>
          <dl className="grid gap-4 sm:grid-cols-2">
            <Dato etiqueta="Nombre comercial">{datos.nombre_comercial}</Dato>
            <Dato etiqueta="Titular">{datos.titular}</Dato>
            <Dato etiqueta="Dirección">{datos.direccion}</Dato>
            <Dato etiqueta="Giro">{datos.giro}</Dato>
            <Dato etiqueta="Nivel de riesgo"><Insignia valor={datos.nivel_riesgo} /></Dato>
            <Dato etiqueta="Fecha de emisión">{fecha(datos.fecha_emision)}</Dato>
            <Dato etiqueta="Vigencia">{datos.tipo_vigencia === "TEMPORAL" ? `Temporal hasta ${fecha(datos.fecha_fin_vigencia)}` : "Indeterminada"}</Dato>
          </dl>
        </Card>
      )}
      <Link to="/consulta" className="text-sm text-blue-800 hover:underline">← Volver a la consulta pública</Link>
    </div>
  );
}
