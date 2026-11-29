-- ============================================================================
-- Compensaciones — ítems de compensación por cargo (migración 044)
-- Idempotente. Diseño: claude/diseno_items_compensacion_v1.md
--
-- item: catálogo por país (bonos, movilización, etc.). tipo = escalón Mercer:
--   garantizado -> COMP2, variable -> COMP3. forma sueldos = n° de sueldos base.
-- cargo_item: ítems asignados a un cargo, con su valor (se sugiere el del catálogo).
-- Anual = valor × (mediana del sueldo base si forma = sueldos) × (12 si mensual).
-- ============================================================================
CREATE TABLE IF NOT EXISTS compensaciones.item (
  id           serial PRIMARY KEY,
  pais         text NOT NULL,
  nombre       text NOT NULL,
  tipo         text NOT NULL CHECK (tipo IN ('garantizado', 'variable')),
  forma        text NOT NULL CHECK (forma IN ('monto', 'sueldos')),
  periodicidad text NOT NULL CHECK (periodicidad IN ('mensual', 'anual')),
  valor        numeric NOT NULL,
  creado_por   text,
  created_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (pais, nombre)
);

CREATE TABLE IF NOT EXISTS compensaciones.cargo_item (
  cargo_empresa_id integer NOT NULL REFERENCES compensaciones.cargo_empresa(id),
  item_id          integer NOT NULL REFERENCES compensaciones.item(id),
  valor            numeric NOT NULL,
  PRIMARY KEY (cargo_empresa_id, item_id)
);
