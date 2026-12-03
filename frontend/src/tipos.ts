export interface Resumen {
  id_solicitud: number;
  codigo_expediente: string | null;
  estado: string;
  estado_etiqueta: string;
  nivel_riesgo: string | null;
  tipo_itse: string | null;
  etapa_observada: string | null;
  procedimiento: string;
  establecimiento: string;
  solicitante: string;
  fecha_creacion: string;
  fecha_presentacion: string | null;
  fecha_limite_evaluacion: string | null;
  fecha_limite_subsanacion: string | null;
  silencio_positivo_aplicable: boolean;
}

export interface DocumentoInfo {
  id_documento: number;
  tipo: string;
  nombre: string;
  tipo_mime: string;
  tamano_bytes: number;
  sha256: string;
  fecha_subida: string;
}

export interface RequisitoInfo {
  id_req_solicitud: number;
  codigo: string;
  descripcion: string;
  obligatorio: boolean;
  estado: string;
  comentario_verificacion: string | null;
  documentos: DocumentoInfo[];
}

export interface Observacion {
  id: string;
  etapa: string;
  codigo_requisito: string | null;
  texto: string;
  estado: string;
  plazo_limite: string;
  creado_en: string;
  respuestas: { texto: string; ids_documento: number[]; fecha: string }[];
  revision: { comentario: string | null; fecha: string } | null;
}

export interface Evento {
  id: string;
  tipo: string;
  estado_anterior: string | null;
  estado_nuevo: string | null;
  rol: string | null;
  fecha: string;
  detalle: Record<string, unknown>;
}

export interface Inspeccion {
  id_inspeccion: number;
  tipo: string;
  estado: string;
  resultado: string | null;
  fecha_programada: string;
  fecha_realizada: string | null;
  id_inspector: number;
  inspector: string;
}

export interface Detalle extends Resumen {
  fecha_fin_vigencia_solicitada: string | null;
  dias_suspendidos: number;
  costo_derecho: number;
  pago_confirmado: boolean;
  solicitante_detalle: {
    tipo_persona: string;
    tipo_documento: string;
    numero_documento: string;
    nombre: string;
    correo: string;
    telefono: string | null;
    representantes: { dni: string; nombre: string; cargo: string; partida_registral: string;
      fecha_vigencia_poder: string; poder_vencido: boolean }[];
  };
  establecimiento_detalle: {
    id_establecimiento: number;
    nombre_comercial: string;
    direccion: string;
    referencia: string | null;
    zona: string;
    giro: string;
    area_m2: number;
    aforo: number;
    numero_pisos: number;
    tiene_sotano: boolean;
    es_patrimonio_cultural: boolean;
    nivel_riesgo_calculado: string;
  };
  requisitos: RequisitoInfo[];
  documentos_subsanacion: DocumentoInfo[];
  fotos_inspeccion: DocumentoInfo[];
  documentos_emitidos: DocumentoInfo[];
  pagos: { monto: number; estado: string; codigo_operacion: string | null; fecha: string }[];
  evaluacion: { resultado: string; sustento: string; nivel_riesgo_reclasificado: string | null; fecha: string } | null;
  inspecciones: Inspeccion[];
  decision: { resultado: string; sustento: string; fecha: string } | null;
  licencia: { numero_licencia: string; estado: string; tipo_vigencia: string; fecha_fin_vigencia: string | null;
    codigo_verificacion: string; fecha_emision: string } | null;
  observaciones: Observacion[];
  eventos: Evento[];
}

export interface Catalogos {
  actividades: { id_actividad: number; codigo_ciiu: string; descripcion: string; riesgo_base: string; activo: boolean }[];
  zonas: { id_zona: number; codigo: string; descripcion: string }[];
  procedimientos: { id_procedimiento: number; codigo: string; nombre: string; costo_derecho: number }[];
}
