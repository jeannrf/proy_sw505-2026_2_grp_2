import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, mensajeError } from "../api";
import { Alerta, Boton, Campo, Card, Dato, Insignia, fecha, inputCls } from "../components/ui";

interface EstadoPublico {
  codigo_expediente: string;
  estado: string;
  estado_etiqueta: string;
  establecimiento: string;
  documento: string;
  fecha_presentacion: string | null;
  fecha_limite_evaluacion: string | null;
  fecha_limite_subsanacion: string | null;
}

export default function Publico() {
  const navegar = useNavigate();
  const [codigo, setCodigo] = useState("");
  const [documento, setDocumento] = useState("");
  const [resultado, setResultado] = useState<EstadoPublico | null>(null);
  const [error, setError] = useState("");
  const [licencia, setLicencia] = useState("");

  async function consultar(e: FormEvent) {
    e.preventDefault();
    setError("");
    setResultado(null);
    try {
      setResultado(await api.get<EstadoPublico>(
        `/publico/expedientes?codigo=${encodeURIComponent(codigo)}&documento=${encodeURIComponent(documento)}`));
    } catch (err) {
      setError(mensajeError(err));
    }
  }

  return (
    <div className="grid gap-6 md:grid-cols-2">
      <div className="md:col-span-2">
        <h1 className="text-2xl font-semibold text-slate-900">Consulta pública</h1>
        <p className="text-sm text-slate-600">Revise el estado de un trámite o verifique la autenticidad de una licencia de funcionamiento.</p>
      </div>
      <Card titulo="Estado de un expediente">
        <form onSubmit={consultar} className="space-y-4">
          <Campo etiqueta="Código de expediente" ayuda="Formato LF-AAAA-NNNNNN">
            <input className={inputCls} required value={codigo} onChange={(e) => setCodigo(e.target.value.toUpperCase())} placeholder="LF-2026-000001" />
          </Campo>
          <Campo etiqueta="DNI o RUC del solicitante">
            <input className={inputCls} required value={documento} onChange={(e) => setDocumento(e.target.value.replace(/\D/g, ""))} maxLength={11} />
          </Campo>
          <Boton type="submit">Consultar</Boton>
          <Alerta>{error}</Alerta>
        </form>
        {resultado && (
          <dl className="mt-5 grid grid-cols-2 gap-4 rounded-lg bg-slate-50 p-4">
            <Dato etiqueta="Expediente">{resultado.codigo_expediente}</Dato>
            <Dato etiqueta="Estado"><Insignia valor={resultado.estado} texto={resultado.estado_etiqueta} /></Dato>
            <Dato etiqueta="Establecimiento">{resultado.establecimiento}</Dato>
            <Dato etiqueta="Documento">{resultado.documento}</Dato>
            <Dato etiqueta="Presentado">{fecha(resultado.fecha_presentacion)}</Dato>
            <Dato etiqueta="Fecha límite">{fecha(resultado.fecha_limite_evaluacion)}</Dato>
          </dl>
        )}
      </Card>
      <Card titulo="Verificar licencia">
        <form onSubmit={(e) => { e.preventDefault(); navegar(`/verificar/${encodeURIComponent(licencia.trim())}`); }} className="space-y-4">
          <Campo etiqueta="Número de licencia o código de verificación" ayuda="Ej. LIC-2026-000001, o escanee el QR impreso en la licencia">
            <input className={inputCls} required value={licencia} onChange={(e) => setLicencia(e.target.value)} />
          </Campo>
          <Boton type="submit">Verificar</Boton>
        </form>
      </Card>
    </div>
  );
}
