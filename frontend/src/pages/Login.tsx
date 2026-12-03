import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { mensajeError } from "../api";
import { rutaInicio, useAuth } from "../auth";
import { Alerta, Boton, Campo, Card, inputCls } from "../components/ui";

const DEMO = ["mesapartes", "evaluador", "inspector", "jefe", "admin"];

export default function Login() {
  const { iniciar } = useAuth();
  const navegar = useNavigate();
  const [correo, setCorreo] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setCargando(true);
    setError("");
    try {
      const u = await iniciar(correo, password);
      navegar(rutaInicio(u));
    } catch (err) {
      setError(mensajeError(err));
    } finally {
      setCargando(false);
    }
  }

  return (
    <div className="mx-auto mt-6 max-w-md space-y-4">
      <Card titulo="Iniciar sesión">
        <form onSubmit={enviar} className="space-y-4">
          <Alerta>{error}</Alerta>
          <Campo etiqueta="Correo electrónico">
            <input className={inputCls} type="email" required value={correo} onChange={(e) => setCorreo(e.target.value)} autoComplete="username" />
          </Campo>
          <Campo etiqueta="Contraseña">
            <input className={inputCls} type="password" required value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
          </Campo>
          <Boton type="submit" cargando={cargando} className="w-full">Ingresar</Boton>
          <p className="text-center text-sm text-slate-600">
            ¿No tiene cuenta? <Link to="/registro" className="font-medium text-blue-800 hover:underline">Regístrese</Link>
          </p>
        </form>
      </Card>
      <Card titulo="Usuarios de prueba (funcionarios)">
        <p className="mb-3 text-xs text-slate-500">Contraseña: <code>Simulif2026!</code></p>
        <div className="flex flex-wrap gap-2">
          {DEMO.map((u) => (
            <button
              key={u}
              type="button"
              onClick={() => { setCorreo(`${u}@simulif.pe`); setPassword("Simulif2026!"); }}
              className="rounded-md border border-slate-300 px-2.5 py-1 text-xs hover:bg-slate-50"
            >
              {u}@simulif.pe
            </button>
          ))}
        </div>
      </Card>
    </div>
  );
}
