-- ============================================================================
-- Compensaciones — ítems en UF (migración 045)
-- Idempotente. forma 'uf' (Chile): anual = valor × UF × (12 si mensual).
-- La UF sale de calculadora.country_config.uf_value (pais = 'chile', la actualiza n8n).
-- ============================================================================
ALTER TABLE compensaciones.item DROP CONSTRAINT IF EXISTS item_forma_check;
ALTER TABLE compensaciones.item ADD CONSTRAINT item_forma_check CHECK (forma IN ('monto', 'sueldos', 'uf'));
