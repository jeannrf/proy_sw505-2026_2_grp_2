// =====================================================================
// SiMuLiF - Modelo físico documental (MongoDB 7)
// Se ejecuta automáticamente al crear el contenedor (docker-entrypoint-initdb.d)
// Ver docs/06_modelo_fisico_datos.md
// =====================================================================
db = db.getSiblingDB("licencias_nosql");

// ---------- observaciones ----------
db.createCollection("observaciones", {
  validator: { $jsonSchema: {
    bsonType: "object",
    required: ["id_solicitud", "codigo_expediente", "etapa", "texto", "estado", "plazo_limite", "creado_por", "creado_en"],
    properties: {
      id_solicitud:      { bsonType: ["int", "long"] },
      codigo_expediente: { bsonType: "string" },
      etapa:             { enum: ["VERIFICACION", "EVALUACION", "INSPECCION"] },
      codigo_requisito:  { bsonType: ["string", "null"] },
      texto:             { bsonType: "string", minLength: 5 },
      estado:            { enum: ["ABIERTA", "RESPONDIDA", "LEVANTADA", "REITERADA"] },
      plazo_limite:      { bsonType: "date" },
      creado_por:        { bsonType: ["int", "long"] },
      creado_en:         { bsonType: "date" },
      respuestas: { bsonType: "array", items: {
        bsonType: "object", required: ["texto", "fecha"],
        properties: {
          texto: { bsonType: "string" },
          ids_documento: { bsonType: "array", items: { bsonType: ["int", "long"] } },
          fecha: { bsonType: "date" } } } },
      revision: { bsonType: ["object", "null"] }
    } } }
});
db.observaciones.createIndex({ id_solicitud: 1, estado: 1 });

// ---------- plantillas_inspeccion ----------
db.createCollection("plantillas_inspeccion");
db.plantillas_inspeccion.createIndex({ codigo_ciiu: 1, nivel_riesgo: 1 }, { unique: true });

// ---------- formularios_inspeccion ----------
db.createCollection("formularios_inspeccion", {
  validator: { $jsonSchema: {
    bsonType: "object",
    required: ["id_inspeccion", "id_solicitud", "tipo", "items", "creado_en"],
    properties: {
      id_inspeccion: { bsonType: ["int", "long"] },
      id_solicitud:  { bsonType: ["int", "long"] },
      tipo:          { enum: ["PREVIA", "POSTERIOR"] },
      items: { bsonType: "array", items: {
        bsonType: "object", required: ["codigo", "pregunta", "respuesta"],
        properties: { respuesta: { enum: ["CUMPLE", "NO_CUMPLE", "NO_APLICA"] } } } },
      resultado: { enum: ["FAVORABLE", "DESFAVORABLE", null] }
    } } }
});
db.formularios_inspeccion.createIndex({ id_inspeccion: 1 }, { unique: true });

// ---------- eventos_expediente (bitácora inmutable) ----------
db.createCollection("eventos_expediente");
db.eventos_expediente.createIndex({ id_solicitud: 1, fecha: 1 });
db.eventos_expediente.createIndex({ tipo: 1, fecha: -1 });

// ---------- auditoria ----------
db.createCollection("auditoria");
db.auditoria.createIndex({ fecha: -1 });
db.auditoria.createIndex({ id_usuario: 1, fecha: -1 });
db.auditoria.createIndex({ accion: 1, fecha: -1 });

// ---------- notificaciones ----------
db.createCollection("notificaciones");
db.notificaciones.createIndex({ id_solicitud: 1, fecha: -1 });
db.notificaciones.createIndex({ destinatario: 1, leida: 1 });

// ---------- Semilla: plantillas de checklist ----------
const itemsBase = [
  { codigo: "EXT-01", pregunta: "¿Cuenta con extintores operativos, con carga vigente y señalizados?" },
  { codigo: "SEN-01", pregunta: "¿Tiene señalización de salidas y rutas de evacuación?" },
  { codigo: "ELE-01", pregunta: "¿El tablero eléctrico tiene interruptores diferenciales y está rotulado?" },
  { codigo: "ELE-02", pregunta: "¿Las instalaciones eléctricas están entubadas, sin cables expuestos?" },
  { codigo: "LUZ-01", pregunta: "¿Cuenta con luces de emergencia operativas?" },
  { codigo: "BOT-01", pregunta: "¿Tiene botiquín de primeros auxilios?" }
];
const itemsAlto = itemsBase.concat([
  { codigo: "TIE-01", pregunta: "¿El pozo a tierra tiene certificado de medición vigente?" },
  { codigo: "DET-01", pregunta: "¿Cuenta con sistema de detección y alarma de incendios?" },
  { codigo: "AFO-01", pregunta: "¿El aforo real coincide con el declarado y está publicado?" },
  { codigo: "EVA-01", pregunta: "¿Las puertas de evacuación abren en el sentido de la evacuación?" }
]);
db.plantillas_inspeccion.insertMany([
  { codigo_ciiu: "*",    nivel_riesgo: "BAJO",     nombre: "Genérica riesgo bajo",     items: itemsBase },
  { codigo_ciiu: "*",    nivel_riesgo: "MEDIO",    nombre: "Genérica riesgo medio",    items: itemsBase },
  { codigo_ciiu: "*",    nivel_riesgo: "ALTO",     nombre: "Genérica riesgo alto",     items: itemsAlto },
  { codigo_ciiu: "*",    nivel_riesgo: "MUY_ALTO", nombre: "Genérica riesgo muy alto", items: itemsAlto },
  { codigo_ciiu: "5610", nivel_riesgo: "MEDIO",    nombre: "Restaurantes",
    items: itemsBase.concat([
      { codigo: "GLP-01", pregunta: "¿Los balones de GLP están fuera de la cocina, con válvula y manguera en buen estado?" },
      { codigo: "CAM-01", pregunta: "¿La campana extractora está limpia y sin grasa acumulada?" } ]) },
  { codigo_ciiu: "5630", nivel_riesgo: "ALTO",     nombre: "Bares y discotecas",
    items: itemsAlto.concat([
      { codigo: "ACU-01", pregunta: "¿Los materiales de acondicionamiento acústico son ignífugos?" } ]) }
]);
