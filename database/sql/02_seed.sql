-- =====================================================================
-- SiMuLiF - Datos semilla (referenciales / ficticios)
-- Los plazos, montos y umbrales son valores de ejemplo: verificar con el
-- TUO de la Ley 28976, el D.S. 002-2018-PCM y el TUPA municipal.
-- =====================================================================
SET search_path TO licencias;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------- Roles ----------
INSERT INTO rol (codigo, descripcion) VALUES
 ('SOLICITANTE', 'Ciudadano o representante que tramita licencias'),
 ('MESA_PARTES', 'Verificación de requisitos'),
 ('EVALUADOR',   'Evaluación de zonificación y compatibilidad de uso'),
 ('INSPECTOR',   'Inspector técnico de seguridad en edificaciones'),
 ('JEFE',        'Jefe de la Subgerencia de Licencias'),
 ('ADMIN',       'Administrador del sistema');

-- ---------- Usuarios internos de prueba (contraseña: Simulif2026!) ----------
INSERT INTO usuario (correo, password_hash, nombres) VALUES
 ('admin@simulif.pe',      crypt('Simulif2026!', gen_salt('bf', 12)), 'Administrador General'),
 ('mesapartes@simulif.pe', crypt('Simulif2026!', gen_salt('bf', 12)), 'María Mesa de Partes'),
 ('evaluador@simulif.pe',  crypt('Simulif2026!', gen_salt('bf', 12)), 'Elena Evaluadora'),
 ('inspector@simulif.pe',  crypt('Simulif2026!', gen_salt('bf', 12)), 'Iván Inspector'),
 ('inspector2@simulif.pe', crypt('Simulif2026!', gen_salt('bf', 12)), 'Inés Inspectora'),
 ('jefe@simulif.pe',       crypt('Simulif2026!', gen_salt('bf', 12)), 'Jorge Jefe de Licencias');

INSERT INTO usuario_rol (id_usuario, id_rol)
SELECT u.id_usuario, r.id_rol FROM usuario u JOIN rol r ON
  (u.correo = 'admin@simulif.pe'      AND r.codigo = 'ADMIN') OR
  (u.correo = 'mesapartes@simulif.pe' AND r.codigo = 'MESA_PARTES') OR
  (u.correo = 'evaluador@simulif.pe'  AND r.codigo = 'EVALUADOR') OR
  (u.correo IN ('inspector@simulif.pe','inspector2@simulif.pe') AND r.codigo = 'INSPECTOR') OR
  (u.correo = 'jefe@simulif.pe'       AND r.codigo = 'JEFE');

-- ---------- Parámetros ----------
INSERT INTO parametro (clave, valor, descripcion) VALUES
 ('UBIGEO_MUNICIPALIDAD',      '150131', 'Distrito de la municipalidad (ficticio: San Isidro)'),
 ('PLAZO_EVAL_BAJO_MEDIO',     '4',  'Días hábiles máximos de evaluación para riesgo bajo/medio (verificar TUO)'),
 ('PLAZO_EVAL_ALTO_MUY_ALTO',  '10', 'Días hábiles máximos de evaluación para riesgo alto/muy alto (verificar TUO)'),
 ('PLAZO_SUBSANACION',         '2',  'Días hábiles para subsanar observaciones (verificar TUO LPAG)'),
 ('MAX_TAMANO_ARCHIVO_MB',     '10', 'Tamaño máximo por archivo'),
 ('INTENTOS_LOGIN_MAX',        '5',  'Intentos fallidos antes de bloquear'),
 ('MINUTOS_BLOQUEO_LOGIN',     '15', 'Minutos de bloqueo de cuenta'),
 ('MINUTOS_URL_FIRMADA',       '15', 'Vigencia de enlaces de descarga');

-- ---------- Feriados 2026 (Perú, referenciales) ----------
INSERT INTO feriado (fecha, descripcion) VALUES
 ('2026-01-01','Año Nuevo'), ('2026-04-02','Jueves Santo'), ('2026-04-03','Viernes Santo'),
 ('2026-05-01','Día del Trabajo'), ('2026-06-07','Batalla de Arica y Día de la Bandera'),
 ('2026-06-29','San Pedro y San Pablo'), ('2026-07-23','Día de la Fuerza Aérea'),
 ('2026-07-28','Fiestas Patrias'), ('2026-07-29','Fiestas Patrias'),
 ('2026-08-06','Batalla de Junín'), ('2026-08-30','Santa Rosa de Lima'),
 ('2026-10-08','Combate de Angamos'), ('2026-11-01','Todos los Santos'),
 ('2026-12-08','Inmaculada Concepción'), ('2026-12-09','Batalla de Ayacucho'),
 ('2026-12-25','Navidad');

-- ---------- Actividades económicas (CIIU Rev.4, riesgo base ficticio) ----------
INSERT INTO actividad_economica (codigo_ciiu, descripcion, riesgo_base, requiere_autorizacion_sectorial, requiere_titulo_profesional) VALUES
 ('4711', 'Venta al por menor en comercios no especializados (bodega, minimarket)', 'BAJO',     FALSE, FALSE),
 ('4771', 'Venta al por menor de prendas de vestir',                                'BAJO',     FALSE, FALSE),
 ('4772', 'Venta al por menor de productos farmacéuticos (botica/farmacia)',        'MEDIO',    TRUE,  TRUE),
 ('5610', 'Restaurantes y servicio móvil de comidas',                               'MEDIO',    FALSE, FALSE),
 ('5630', 'Bares, discotecas y otras actividades de servicio de bebidas',           'ALTO',     FALSE, FALSE),
 ('8620', 'Consultorios médicos y odontológicos',                                   'MEDIO',    TRUE,  TRUE),
 ('9311', 'Gimnasios y gestión de instalaciones deportivas',                        'MEDIO',    FALSE, FALSE),
 ('4730', 'Venta al por menor de combustibles (grifo)',                             'MUY_ALTO', TRUE,  FALSE),
 ('6201', 'Programación informática (oficina administrativa)',                     'BAJO',     FALSE, FALSE),
 ('9602', 'Peluquería y otros tratamientos de belleza',                             'BAJO',     FALSE, FALSE);

-- ---------- Zonificación de referencia (ficticia) ----------
INSERT INTO zona (codigo, descripcion, ubigeo) VALUES
 ('RDM', 'Residencial de densidad media', '150131'),
 ('CV',  'Comercio vecinal',              '150131'),
 ('CZ',  'Comercio zonal',                '150131'),
 ('CM',  'Comercio metropolitano',        '150131'),
 ('I1',  'Industria elemental',           '150131');

-- Matriz de compatibilidad (ficticia)
INSERT INTO compatibilidad_uso (id_zona, id_actividad, compatible, observacion)
SELECT z.id_zona, a.id_actividad,
  CASE
    WHEN z.codigo = 'RDM' THEN a.codigo_ciiu IN ('4711','6201','9602','8620')
    WHEN z.codigo = 'CV'  THEN a.codigo_ciiu IN ('4711','4771','4772','5610','6201','9602','8620','9311')
    WHEN z.codigo = 'CZ'  THEN a.codigo_ciiu <> '4730'
    WHEN z.codigo = 'CM'  THEN TRUE
    WHEN z.codigo = 'I1'  THEN a.codigo_ciiu IN ('4730','6201','4711')
  END,
  'Dato de referencia ficticio'
FROM zona z CROSS JOIN actividad_economica a;

-- ---------- Umbrales de riesgo (ficticios, parametrizables) ----------
INSERT INTO umbral_riesgo (criterio, valor_desde, valor_hasta, nivel) VALUES
 ('AREA',  0,    100,  'BAJO'),
 ('AREA',  100,  500,  'MEDIO'),
 ('AREA',  500,  1500, 'ALTO'),
 ('AREA',  1500, NULL, 'MUY_ALTO'),
 ('AFORO', 0,    50,   'BAJO'),
 ('AFORO', 50,   200,  'MEDIO'),
 ('AFORO', 200,  1000, 'ALTO'),
 ('AFORO', 1000, NULL, 'MUY_ALTO');

-- ---------- Procedimientos ----------
INSERT INTO procedimiento (codigo, nombre, costo_derecho) VALUES
 ('LF_INDETERMINADA', 'Licencia de funcionamiento de vigencia indeterminada', 150.00),
 ('LF_TEMPORAL',      'Licencia de funcionamiento de vigencia temporal',      120.00);

-- ---------- Requisitos ----------
INSERT INTO requisito (codigo, descripcion) VALUES
 ('DJ_SOLICITUD',     'Solicitud de licencia con carácter de declaración jurada (generada por el sistema)'),
 ('VIGENCIA_PODER',   'Vigencia de poder del representante legal'),
 ('DJ_SEGURIDAD',     'Declaración jurada de cumplimiento de condiciones de seguridad (riesgo bajo/medio)'),
 ('PLANO_UBICACION',  'Plano de ubicación y arquitectura (riesgo alto/muy alto)'),
 ('PLANO_ELECTRICO',  'Plano de instalaciones eléctricas (riesgo alto/muy alto)'),
 ('PLAN_SEGURIDAD',   'Plan de seguridad / evacuación (riesgo alto/muy alto)'),
 ('CERT_POZO_TIERRA', 'Certificado de medición del sistema de puesta a tierra (riesgo alto/muy alto)'),
 ('TITULO_PROF',      'Copia del título profesional (servicios que lo requieren)'),
 ('AUT_SECTORIAL',    'Autorización sectorial (giros que la requieren)'),
 ('AUT_CULTURA',      'Autorización del Ministerio de Cultura (inmueble patrimonio cultural)'),
 ('FOTOS_LOCAL',      'Fotografías del exterior e interior del local');

INSERT INTO requisito_procedimiento (id_procedimiento, id_requisito, obligatorio, aplica_tipo_persona, aplica_riesgos, condicion_especial)
SELECT p.id_procedimiento, r.id_requisito, x.obligatorio, x.persona::aplica_persona, x.riesgos::nivel_riesgo[], x.cond::condicion_especial
FROM procedimiento p
CROSS JOIN (VALUES
  ('DJ_SOLICITUD',     TRUE,  'AMBAS',    '{BAJO,MEDIO,ALTO,MUY_ALTO}', 'NINGUNA'),
  ('VIGENCIA_PODER',   TRUE,  'JURIDICA', '{BAJO,MEDIO,ALTO,MUY_ALTO}', 'NINGUNA'),
  ('DJ_SEGURIDAD',     TRUE,  'AMBAS',    '{BAJO,MEDIO}',               'NINGUNA'),
  ('PLANO_UBICACION',  TRUE,  'AMBAS',    '{ALTO,MUY_ALTO}',            'NINGUNA'),
  ('PLANO_ELECTRICO',  TRUE,  'AMBAS',    '{ALTO,MUY_ALTO}',            'NINGUNA'),
  ('PLAN_SEGURIDAD',   TRUE,  'AMBAS',    '{ALTO,MUY_ALTO}',            'NINGUNA'),
  ('CERT_POZO_TIERRA', TRUE,  'AMBAS',    '{ALTO,MUY_ALTO}',            'NINGUNA'),
  ('TITULO_PROF',      TRUE,  'AMBAS',    '{BAJO,MEDIO,ALTO,MUY_ALTO}', 'TITULO_PROF'),
  ('AUT_SECTORIAL',    TRUE,  'AMBAS',    '{BAJO,MEDIO,ALTO,MUY_ALTO}', 'AUT_SECTORIAL'),
  ('AUT_CULTURA',      TRUE,  'AMBAS',    '{BAJO,MEDIO,ALTO,MUY_ALTO}', 'PATRIMONIO'),
  ('FOTOS_LOCAL',      FALSE, 'AMBAS',    '{BAJO,MEDIO,ALTO,MUY_ALTO}', 'NINGUNA')
) AS x(codigo, obligatorio, persona, riesgos, cond)
JOIN requisito r ON r.codigo = x.codigo;
