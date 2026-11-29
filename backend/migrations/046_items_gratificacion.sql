-- ============================================================================
-- Compensaciones — gratificación legal Chile como ítem (migración 046)
-- Idempotente. forma 'gratificacion' (art. 50): mensual = min(25% × mediana base, 4,75 IMM / 12),
-- anual = × 12; valor y periodicidad no se usan. IMM y tope: calculadora.country_config.tasas
-- (pais = 'chile', SUELDO_MINIMO y GRATIFICACION_MAX_IMM), igual que la calculadora.
-- ============================================================================
ALTER TABLE compensaciones.item DROP CONSTRAINT IF EXISTS item_forma_check;
ALTER TABLE compensaciones.item ADD CONSTRAINT item_forma_check CHECK (forma IN ('monto', 'sueldos', 'uf', 'gratificacion'));
