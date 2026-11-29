-- ============================================================================
-- Compensaciones — perfil lector (migración 042)
-- Idempotente. lector = true -> ve todas las pestañas de sus `paises`, sin editar.
--   UPDATE compensaciones.acceso SET lector = true WHERE username = 'usuario';
-- ============================================================================
ALTER TABLE compensaciones.acceso ADD COLUMN IF NOT EXISTS lector boolean NOT NULL DEFAULT false;
