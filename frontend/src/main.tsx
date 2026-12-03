import { StrictMode, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./index.css";
import { AuthProvider, rutaInicio, useAuth } from "./auth";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Registro from "./pages/Registro";
import Publico from "./pages/Publico";
import Verificar from "./pages/Verificar";
import Establecimientos from "./pages/Establecimientos";
import MisSolicitudes from "./pages/MisSolicitudes";
import SolicitudPage from "./pages/Solicitud";
import Bandeja from "./pages/Bandeja";
import Expediente from "./pages/Expediente";
import Panel from "./pages/Panel";
import Admin from "./pages/Admin";

function Protegida({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { usuario, tiene } = useAuth();
  if (!usuario) return <Navigate to="/login" replace />;
  if (!tiene(...roles)) return <Navigate to={rutaInicio(usuario)} replace />;
  return <>{children}</>;
}

function Inicio() {
  const { usuario } = useAuth();
  return <Navigate to={usuario ? rutaInicio(usuario) : "/consulta"} replace />;
}

const INTERNOS = ["MESA_PARTES", "EVALUADOR", "INSPECTOR", "JEFE", "ADMIN"];

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Inicio />} />
            <Route path="login" element={<Login />} />
            <Route path="registro" element={<Registro />} />
            <Route path="consulta" element={<Publico />} />
            <Route path="verificar/:codigo" element={<Verificar />} />
            <Route path="establecimientos" element={<Protegida roles={["SOLICITANTE"]}><Establecimientos /></Protegida>} />
            <Route path="mis-solicitudes" element={<Protegida roles={["SOLICITANTE"]}><MisSolicitudes /></Protegida>} />
            <Route path="solicitudes/:id" element={<Protegida roles={["SOLICITANTE"]}><SolicitudPage /></Protegida>} />
            <Route path="bandeja" element={<Protegida roles={INTERNOS}><Bandeja /></Protegida>} />
            <Route path="expedientes/:id" element={<Protegida roles={INTERNOS}><Expediente /></Protegida>} />
            <Route path="panel" element={<Protegida roles={["JEFE", "ADMIN"]}><Panel /></Protegida>} />
            <Route path="admin" element={<Protegida roles={["ADMIN"]}><Admin /></Protegida>} />
            <Route path="*" element={<Inicio />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
);
