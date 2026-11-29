-- ============================================================================
-- Compensaciones — descriptores cargados a mano (migración 041)
-- Idempotente. Los llena `carga_compensaciones.py descriptores <excel>`.
--
-- n8n pisa description/requirements en cada sincronización; estas columnas no
-- las toca. Si tienen texto, le ganan a las de Snowflake (repository.cargos_empresa).
-- ============================================================================

ALTER TABLE compensaciones.cargo_empresa
    ADD COLUMN IF NOT EXISTS description_manual  text,   -- objetivo + responsabilidades
    ADD COLUMN IF NOT EXISTS requirements_manual text;
