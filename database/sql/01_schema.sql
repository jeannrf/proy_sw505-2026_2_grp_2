-- =====================================================================
-- SiMuLiF - Modelo físico relacional (PostgreSQL 16)
-- Esquema: licencias
-- Ver docs/06_modelo_fisico_datos.md
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS licencias;
SET search_path TO licencias;

-- ---------- Tipos enumerados ----------
CREATE TYPE tipo_persona      AS ENUM ('NATURAL', 'JURIDICA');
CREATE TYPE tipo_documento    AS ENUM ('DNI', 'RUC');
CREATE TYPE nivel_riesgo      AS ENUM ('BAJO', 'MEDIO', 'ALTO', 'MUY_ALTO');
CREATE TYPE tipo_itse         AS ENUM ('PREVIA', 'POSTERIOR');
CREATE TYPE estado_solicitud  AS ENUM (
  'BORRADOR', 'PRESENTADO', 'EN_EVALUACION', 'EN_INSPECCION', 'PENDIENTE_DECISION',
  'OBSERVADO', 'SUBSANADO', 'LICENCIA_EMITIDA', 'DENEGADO', 'IMPROCEDENTE', 'ABANDONADO');
CREATE TYPE etapa_expediente  AS ENUM ('VERIFICACION', 'EVALUACION', 'INSPECCION');
CREATE TYPE estado_requisito  AS ENUM ('PENDIENTE', 'ADJUNTADO', 'CONFORME', 'OBSERVADO');
CREATE TYPE tipo_doc_archivo  AS ENUM ('REQUISITO', 'SUBSANACION', 'FOTO_INSPECCION', 'CARGO', 'LICENCIA', 'RESOLUCION');
CREATE TYPE estado_pago       AS ENUM ('PENDIENTE', 'CONFIRMADO', 'RECHAZADO');
CREATE TYPE resultado_zonif   AS ENUM ('COMPATIBLE', 'NO_COMPATIBLE', 'NO_REGISTRADO');
CREATE TYPE estado_inspeccion AS ENUM ('PROGRAMADA', 'REALIZADA', 'CANCELADA');
CREATE TYPE resultado_insp    AS ENUM ('FAVORABLE', 'DESFAVORABLE');
CREATE TYPE resultado_decision AS ENUM ('APROBADA', 'DENEGADA', 'IMPROCEDENTE');
CREATE TYPE tipo_vigencia     AS ENUM ('INDETERMINADA', 'TEMPORAL');
CREATE TYPE estado_licencia   AS ENUM ('VIGENTE', 'SUSPENDIDA', 'REVOCADA', 'VENCIDA');
CREATE TYPE aplica_persona    AS ENUM ('NATURAL', 'JURIDICA', 'AMBAS');
CREATE TYPE condicion_especial AS ENUM ('NINGUNA', 'PATRIMONIO', 'AUT_SECTORIAL', 'TITULO_PROF');
CREATE TYPE criterio_riesgo   AS ENUM ('AREA', 'AFORO');

-- ---------- Seguridad ----------
CREATE TABLE rol (
  id_rol      SMALLSERIAL PRIMARY KEY,
  codigo      VARCHAR(20) NOT NULL UNIQUE,
  descripcion VARCHAR(100) NOT NULL
);

CREATE TABLE solicitante (
  id_solicitante   BIGSERIAL PRIMARY KEY,
  tipo_persona     tipo_persona   NOT NULL,
  tipo_documento   tipo_documento NOT NULL,
  numero_documento VARCHAR(11)    NOT NULL UNIQUE,
  nombres          VARCHAR(100),
  apellidos        VARCHAR(100),
  razon_social     VARCHAR(200),
  correo           VARCHAR(150) NOT NULL,
  telefono         VARCHAR(20),
  direccion_contacto VARCHAR(250),
  creado_en        TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_doc_por_tipo CHECK (
    (tipo_persona = 'NATURAL'  AND tipo_documento = 'DNI' AND numero_documento ~ '^[0-9]{8}$'  AND nombres IS NOT NULL) OR
    (tipo_persona = 'JURIDICA' AND tipo_documento = 'RUC' AND numero_documento ~ '^(10|20)[0-9]{9}$' AND razon_social IS NOT NULL))
);

CREATE TABLE usuario (
  id_usuario        BIGSERIAL PRIMARY KEY,
  correo            VARCHAR(150) NOT NULL UNIQUE,
  password_hash     VARCHAR(255) NOT NULL,
  nombres           VARCHAR(150) NOT NULL,
  activo            BOOLEAN NOT NULL DEFAULT TRUE,
  intentos_fallidos SMALLINT NOT NULL DEFAULT 0,
  bloqueado_hasta   TIMESTAMPTZ,
  id_solicitante    BIGINT UNIQUE REFERENCES solicitante(id_solicitante),
  creado_en         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE usuario_rol (
  id_usuario BIGINT   NOT NULL REFERENCES usuario(id_usuario) ON DELETE CASCADE,
  id_rol     SMALLINT NOT NULL REFERENCES rol(id_rol),
  PRIMARY KEY (id_usuario, id_rol)
);

CREATE TABLE representante (
  id_representante   BIGSERIAL PRIMARY KEY,
  id_solicitante     BIGINT NOT NULL REFERENCES solicitante(id_solicitante) ON DELETE CASCADE,
  dni                CHAR(8) NOT NULL CHECK (dni ~ '^[0-9]{8}$'),
  nombres            VARCHAR(100) NOT NULL,
  apellidos          VARCHAR(100) NOT NULL,
  cargo              VARCHAR(80)  NOT NULL,
  partida_registral  VARCHAR(20)  NOT NULL,
  asiento            VARCHAR(20),
  fecha_vigencia_poder DATE NOT NULL,
  UNIQUE (id_solicitante, dni)
);

-- ---------- Catálogos ----------
CREATE TABLE actividad_economica (
  id_actividad   SERIAL PRIMARY KEY,
  codigo_ciiu    VARCHAR(6)   NOT NULL UNIQUE,
  descripcion    VARCHAR(200) NOT NULL,
  riesgo_base    nivel_riesgo NOT NULL,
  requiere_autorizacion_sectorial BOOLEAN NOT NULL DEFAULT FALSE,
  requiere_titulo_profesional     BOOLEAN NOT NULL DEFAULT FALSE,
  activo         BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE zona (
  id_zona     SERIAL PRIMARY KEY,
  codigo      VARCHAR(10)  NOT NULL UNIQUE,
  descripcion VARCHAR(150) NOT NULL,
  ubigeo      CHAR(6)      NOT NULL
);

CREATE TABLE compatibilidad_uso (
  id_zona      INT NOT NULL REFERENCES zona(id_zona),
  id_actividad INT NOT NULL REFERENCES actividad_economica(id_actividad),
  compatible   BOOLEAN NOT NULL,
  observacion  VARCHAR(250),
  PRIMARY KEY (id_zona, id_actividad)
);

CREATE TABLE umbral_riesgo (
  id_umbral    SERIAL PRIMARY KEY,
  criterio     criterio_riesgo NOT NULL,
  valor_desde  NUMERIC(10,2) NOT NULL,
  valor_hasta  NUMERIC(10,2),               -- NULL = sin tope
  nivel        nivel_riesgo NOT NULL,
  CHECK (valor_hasta IS NULL OR valor_hasta > valor_desde)
);

CREATE TABLE procedimiento (
  id_procedimiento SERIAL PRIMARY KEY,
  codigo           VARCHAR(30)  NOT NULL UNIQUE,
  nombre           VARCHAR(150) NOT NULL,
  costo_derecho    NUMERIC(10,2) NOT NULL CHECK (costo_derecho >= 0),
  activo           BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE requisito (
  id_requisito      SERIAL PRIMARY KEY,
  codigo            VARCHAR(30)  NOT NULL UNIQUE,
  descripcion       VARCHAR(300) NOT NULL,
  formato_permitido VARCHAR(50)  NOT NULL DEFAULT 'PDF,JPG,PNG'
);

CREATE TABLE requisito_procedimiento (
  id_procedimiento   INT NOT NULL REFERENCES procedimiento(id_procedimiento),
  id_requisito       INT NOT NULL REFERENCES requisito(id_requisito),
  obligatorio        BOOLEAN NOT NULL DEFAULT TRUE,
  aplica_tipo_persona aplica_persona NOT NULL DEFAULT 'AMBAS',
  aplica_riesgos     nivel_riesgo[] NOT NULL DEFAULT ARRAY['BAJO','MEDIO','ALTO','MUY_ALTO']::nivel_riesgo[],
  condicion_especial condicion_especial NOT NULL DEFAULT 'NINGUNA',
  PRIMARY KEY (id_procedimiento, id_requisito)
);

CREATE TABLE parametro (
  clave       VARCHAR(50) PRIMARY KEY,
  valor       VARCHAR(100) NOT NULL,
  descripcion VARCHAR(200) NOT NULL
);

CREATE TABLE feriado (
  fecha       DATE PRIMARY KEY,
  descripcion VARCHAR(100) NOT NULL
);

-- ---------- Establecimiento ----------
CREATE TABLE establecimiento (
  id_establecimiento BIGSERIAL PRIMARY KEY,
  id_solicitante     BIGINT NOT NULL REFERENCES solicitante(id_solicitante),
  nombre_comercial   VARCHAR(150) NOT NULL,
  direccion          VARCHAR(250) NOT NULL,
  referencia         VARCHAR(250),
  ubigeo             CHAR(6) NOT NULL,
  codigo_catastral   VARCHAR(30),
  id_zona            INT NOT NULL REFERENCES zona(id_zona),
  id_actividad       INT NOT NULL REFERENCES actividad_economica(id_actividad),
  area_m2            NUMERIC(10,2) NOT NULL CHECK (area_m2 > 0 AND area_m2 <= 50000),
  aforo              INT NOT NULL CHECK (aforo >= 1),
  numero_pisos       SMALLINT NOT NULL CHECK (numero_pisos >= 1),
  tiene_sotano       BOOLEAN NOT NULL DEFAULT FALSE,
  es_patrimonio_cultural BOOLEAN NOT NULL DEFAULT FALSE,
  nivel_riesgo_calculado nivel_riesgo NOT NULL,
  creado_en          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------- Expediente ----------
CREATE SEQUENCE seq_expediente;
CREATE SEQUENCE seq_licencia;

CREATE TABLE solicitud (
  id_solicitud        BIGSERIAL PRIMARY KEY,
  codigo_expediente   VARCHAR(20) UNIQUE,                -- LF-AAAA-NNNNNN, se asigna al presentar
  id_solicitante      BIGINT NOT NULL REFERENCES solicitante(id_solicitante),
  id_establecimiento  BIGINT NOT NULL REFERENCES establecimiento(id_establecimiento),
  id_procedimiento    INT    NOT NULL REFERENCES procedimiento(id_procedimiento),
  estado              estado_solicitud NOT NULL DEFAULT 'BORRADOR',
  nivel_riesgo        nivel_riesgo,
  tipo_itse           tipo_itse,
  etapa_observada     etapa_expediente,
  fecha_creacion      TIMESTAMPTZ NOT NULL DEFAULT now(),
  fecha_presentacion  TIMESTAMPTZ,
  fecha_limite_evaluacion  DATE,
  fecha_limite_subsanacion DATE,
  dias_suspendidos    INT NOT NULL DEFAULT 0,
  silencio_positivo_aplicable BOOLEAN NOT NULL DEFAULT FALSE,
  fecha_fin_vigencia_solicitada DATE,                    -- solo licencia temporal
  version             INT NOT NULL DEFAULT 0,            -- bloqueo optimista
  CONSTRAINT ck_presentada CHECK (estado = 'BORRADOR' OR
    (codigo_expediente IS NOT NULL AND fecha_presentacion IS NOT NULL AND nivel_riesgo IS NOT NULL AND tipo_itse IS NOT NULL))
);
-- RN-03: una sola solicitud en trámite por establecimiento
CREATE UNIQUE INDEX ux_solicitud_en_tramite ON solicitud(id_establecimiento)
  WHERE estado NOT IN ('LICENCIA_EMITIDA','DENEGADO','IMPROCEDENTE','ABANDONADO');
CREATE INDEX ix_solicitud_estado_fecha ON solicitud(estado, fecha_limite_evaluacion);
CREATE INDEX ix_solicitud_solicitante  ON solicitud(id_solicitante);

CREATE TABLE requisito_solicitud (
  id_req_solicitud BIGSERIAL PRIMARY KEY,
  id_solicitud     BIGINT NOT NULL REFERENCES solicitud(id_solicitud) ON DELETE CASCADE,
  id_requisito     INT    NOT NULL REFERENCES requisito(id_requisito),
  obligatorio      BOOLEAN NOT NULL,
  estado           estado_requisito NOT NULL DEFAULT 'PENDIENTE',
  comentario_verificacion VARCHAR(500),
  UNIQUE (id_solicitud, id_requisito)
);

CREATE TABLE documento (
  id_documento     BIGSERIAL PRIMARY KEY,
  id_solicitud     BIGINT NOT NULL REFERENCES solicitud(id_solicitud) ON DELETE CASCADE,
  id_req_solicitud BIGINT REFERENCES requisito_solicitud(id_req_solicitud),
  tipo             tipo_doc_archivo NOT NULL,
  nombre_original  VARCHAR(255) NOT NULL,
  clave_objeto     VARCHAR(300) NOT NULL UNIQUE,
  tipo_mime        VARCHAR(50)  NOT NULL CHECK (tipo_mime IN ('application/pdf','image/jpeg','image/png')),
  tamano_bytes     BIGINT NOT NULL CHECK (tamano_bytes > 0 AND tamano_bytes <= 10485760),
  sha256           CHAR(64) NOT NULL,
  subido_por       BIGINT NOT NULL REFERENCES usuario(id_usuario),
  fecha_subida     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_documento_solicitud ON documento(id_solicitud);

CREATE TABLE pago (
  id_pago          BIGSERIAL PRIMARY KEY,
  id_solicitud     BIGINT NOT NULL REFERENCES solicitud(id_solicitud),
  monto            NUMERIC(10,2) NOT NULL CHECK (monto >= 0),
  codigo_operacion VARCHAR(40) UNIQUE,
  estado           estado_pago NOT NULL DEFAULT 'PENDIENTE',
  fecha            TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_pago_solicitud ON pago(id_solicitud);

CREATE TABLE evaluacion_zonificacion (
  id_evaluacion   BIGSERIAL PRIMARY KEY,
  id_solicitud    BIGINT NOT NULL UNIQUE REFERENCES solicitud(id_solicitud),
  id_zona         INT NOT NULL REFERENCES zona(id_zona),
  resultado       resultado_zonif NOT NULL,
  sustento        VARCHAR(1000) NOT NULL,
  nivel_riesgo_reclasificado nivel_riesgo,
  id_evaluador    BIGINT NOT NULL REFERENCES usuario(id_usuario),
  fecha           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inspeccion (
  id_inspeccion    BIGSERIAL PRIMARY KEY,
  id_solicitud     BIGINT NOT NULL REFERENCES solicitud(id_solicitud),
  tipo             tipo_itse NOT NULL,
  id_inspector     BIGINT NOT NULL REFERENCES usuario(id_usuario),
  fecha_programada TIMESTAMPTZ NOT NULL,
  fecha_realizada  TIMESTAMPTZ,
  estado           estado_inspeccion NOT NULL DEFAULT 'PROGRAMADA',
  resultado        resultado_insp,
  id_formulario    VARCHAR(24),                         -- ObjectId en MongoDB
  CHECK (estado <> 'REALIZADA' OR (resultado IS NOT NULL AND fecha_realizada IS NOT NULL))
);
CREATE UNIQUE INDEX ux_inspector_horario ON inspeccion(id_inspector, fecha_programada) WHERE estado = 'PROGRAMADA';
CREATE INDEX ix_inspeccion_solicitud ON inspeccion(id_solicitud);

CREATE TABLE decision (
  id_decision    BIGSERIAL PRIMARY KEY,
  id_solicitud   BIGINT NOT NULL UNIQUE REFERENCES solicitud(id_solicitud),
  resultado      resultado_decision NOT NULL,
  sustento       VARCHAR(2000) NOT NULL,
  id_usuario     BIGINT NOT NULL REFERENCES usuario(id_usuario),
  fecha          TIMESTAMPTZ NOT NULL DEFAULT now(),
  id_documento_resolucion BIGINT REFERENCES documento(id_documento)
);

CREATE TABLE licencia (
  id_licencia         BIGSERIAL PRIMARY KEY,
  numero_licencia     VARCHAR(20) NOT NULL UNIQUE,     -- LIC-AAAA-NNNNNN
  id_solicitud        BIGINT NOT NULL UNIQUE REFERENCES solicitud(id_solicitud),
  fecha_emision       TIMESTAMPTZ NOT NULL DEFAULT now(),
  tipo_vigencia       tipo_vigencia NOT NULL,
  fecha_fin_vigencia  DATE,
  estado              estado_licencia NOT NULL DEFAULT 'VIGENTE',
  codigo_verificacion VARCHAR(32) NOT NULL UNIQUE,
  id_documento_pdf    BIGINT REFERENCES documento(id_documento),
  CHECK ((tipo_vigencia = 'TEMPORAL') = (fecha_fin_vigencia IS NOT NULL))
);
