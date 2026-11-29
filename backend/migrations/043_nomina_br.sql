-- ============================================================================
-- Compensaciones — nómina de Brasil (migración 043)
-- Idempotente. n8n copia landing.memphis_brasil.funcionarios (VINCULO_EMPREG = 1) desde Snowflake
-- con upsert por chave; no borra: la salida se marca con dt_deslig y v_dotacion la filtra.
-- Sin empresa, centro de costo, jefe ni foto (Memphis no los trae en landing).
-- ============================================================================
CREATE TABLE IF NOT EXISTS compensaciones.nomina_br (
  chave integer PRIMARY KEY,          -- funcionarios.CHAVE
  codigo text NOT NULL,               -- matrícula, se muestra como documento
  nome text NOT NULL,
  chave_cargo integer,                -- = cargo_empresa.id_origen (pais 'BR')
  cargo text,
  dt_admissao date,
  dt_deslig date,
  salario numeric,                    -- VLR_SALARIO_NORMAL, mensual
  sincronizado_at timestamptz NOT NULL DEFAULT now()
);
GRANT SELECT, INSERT, UPDATE ON compensaciones.nomina_br TO n8n_user;

-- v_dotacion = la de la 038 + rama BR. En una transacción: si el CREATE falla, queda la vista anterior.
BEGIN;
DROP VIEW IF EXISTS compensaciones.v_dotacion;
CREATE VIEW compensaciones.v_dotacion AS
SELECT 'CL' AS pais, e.id AS employee_id, e.rut AS documento, e.full_name AS nombre, e.role_id,
       e.name_role AS cargo_buk, a.first_level_name AS empresa,
       COALESCE(e.cost_center, a.cost_center) AS centro_costo,
       e.rut_boss AS jefe, e.active_since AS fecha_ingreso, e.picture_url AS url_picture, e.base_wage
FROM rh.employees e LEFT JOIN rh.areas a ON a.id = e.area_id
WHERE e.status = 'activo'
UNION ALL
SELECT 'PE', e.id, e.document_number, e.full_name, e.role_id, e.name_role,
       a.first_level_name, COALESCE(e.cost_center, a.cost_center),
       e.dni_boss, e.active_since, NULL::text, e.base_wage  -- rh_peru.employees no tiene picture_url
FROM rh_peru.employees e LEFT JOIN rh_peru.areas a ON a.id = e.area_id
WHERE e.status = 'activo' AND e.document_number NOT IN ('00000000', '11111111')
UNION ALL
SELECT 'BR', n.chave, n.codigo, n.nome, n.chave_cargo, n.cargo,
       NULL::text, NULL::text, NULL::text, n.dt_admissao, NULL::text, n.salario
FROM compensaciones.nomina_br n
WHERE n.dt_deslig IS NULL;
COMMIT;
