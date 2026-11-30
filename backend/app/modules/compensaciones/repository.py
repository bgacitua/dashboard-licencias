"""Acceso a datos del módulo: consultas de CONTEXTO_DATOS, todas con binds."""
from sqlalchemy import text
from sqlalchemy.orm import Session


def estudios(db: Session, paises: list[str] | None):
    """`paises=None` (admin) trae todos."""
    return db.execute(text("""
        SELECT e.id, e.vista, e.pais, e.anio, e.moneda, e.factor_mensual,
               -- solo Chile, de la calculadora (las actualiza n8n): UF para ítems en UF, tasas para la gratificación
               cc.uf_value AS uf, cc.tasas
        FROM compensaciones.estudio e
        LEFT JOIN calculadora.country_config cc ON e.pais = 'CL' AND cc.pais = 'chile'
        WHERE CAST(:paises AS text[]) IS NULL OR e.pais = ANY(CAST(:paises AS text[]))
        ORDER BY e.pais, e.anio DESC
    """), {"paises": paises}).mappings().all()


def acceso(db: Session, username: str):
    """{admin, lector, paises} del usuario en el módulo; None si no tiene fila."""
    return db.execute(text(
        "SELECT admin, lector, paises FROM compensaciones.acceso WHERE username = :username"
    ), {"username": username}).mappings().first()


def get_estudio(db: Session, estudio_id: int):
    return db.execute(text("""
        SELECT id, vista, pais, anio, moneda, factor_mensual
        FROM compensaciones.estudio WHERE id = :id
    """), {"id": estudio_id}).mappings().first()


def candidatos(db: Session, estudio_id: int, q: str, umbral: float, limite: int):
    """Consulta 1: top cargos por coseno. `q` es el embedding como '[v1,v2,...]'."""
    return db.execute(text("""
        SELECT * FROM (
          SELECT DISTINCT ON (p.cargo_codigo)
                 p.cargo_codigo, p.titulo, p.familia, p.subfamilia, p.titulo_tipico, p.descripcion,
                 1 - (v.embedding <=> CAST(:q AS vector)) AS similitud
          FROM compensaciones.puesto_vec v
          JOIN compensaciones.puesto p ON p.id = v.puesto_id
          WHERE p.estudio_id = :estudio_id
          ORDER BY p.cargo_codigo, v.embedding <=> CAST(:q AS vector)
        ) t
        WHERE similitud >= :umbral
        ORDER BY similitud DESC LIMIT :limite
    """), {"q": q, "estudio_id": estudio_id, "umbral": umbral, "limite": limite}).mappings().all()


def niveles(db: Session, estudio_id: int, cargos: list[str]):
    """Consulta 2: niveles comunes a todos los cargos, con COMP1.promedio."""
    return db.execute(text("""
        SELECT n.codigo, n.nombre
        FROM compensaciones.v_mercado m
        JOIN compensaciones.nivel n ON n.codigo = m.nivel_codigo
        WHERE m.estudio_id = :estudio_id AND m.cargo_codigo = ANY(:cargos)
          AND m.medida_codigo = 'COMP1' AND m.promedio IS NOT NULL
        GROUP BY n.codigo, n.nombre, n.altura
        HAVING count(DISTINCT m.cargo_codigo) = cardinality(CAST(:cargos AS text[]))
        ORDER BY n.altura, n.codigo
    """), {"estudio_id": estudio_id, "cargos": cargos}).mappings().all()


def detalle(db: Session, estudio_id: int, nivel: str, cargos: list[str]):
    """Consulta 3: cada cargo y su(s) subfamilia(s) en el nivel."""
    return db.execute(text("""
        SELECT CASE WHEN m.es_core THEN 'subfamilia' ELSE 'cargo' END AS tipo,
               m.cargo_codigo, m.titulo, m.medida_codigo, m.n_companias, m.n_observaciones,
               m.p25, m.mediana, m.promedio, m.p75
        FROM compensaciones.v_mercado m
        WHERE m.estudio_id = :estudio_id AND m.nivel_codigo = :nivel
          AND m.medida_codigo IN ('COMP1', 'COMP2', 'COMP3_REAL')
          AND (m.cargo_codigo = ANY(:cargos)
               OR (m.es_core AND m.subfamilia_codigo IN (
                     SELECT subfamilia_codigo FROM compensaciones.puesto
                     WHERE estudio_id = :estudio_id AND cargo_codigo = ANY(:cargos))))
        ORDER BY m.es_core, m.titulo, m.medida_codigo
    """), {"estudio_id": estudio_id, "nivel": nivel, "cargos": cargos}).mappings().all()


def hibrido(db: Session, estudio_id: int, nivel: str, cargos: list[str]):
    """Consulta 4: promedio simple de los cargos elegidos."""
    return db.execute(text("""
        SELECT m.medida_codigo,
               CASE WHEN count(m.p25)      = count(*) THEN avg(m.p25)      END AS p25,
               CASE WHEN count(m.mediana)  = count(*) THEN avg(m.mediana)  END AS mediana,
               CASE WHEN count(m.promedio) = count(*) THEN avg(m.promedio) END AS promedio,
               CASE WHEN count(m.p75)      = count(*) THEN avg(m.p75)      END AS p75
        FROM compensaciones.v_mercado m
        WHERE m.estudio_id = :estudio_id AND m.nivel_codigo = :nivel
          AND m.cargo_codigo = ANY(:cargos) AND NOT m.es_core
          AND m.medida_codigo IN ('COMP1', 'COMP2', 'COMP3_REAL')
        GROUP BY m.medida_codigo
    """), {"estudio_id": estudio_id, "nivel": nivel, "cargos": cargos}).mappings().all()


def guardar_analisis(db: Session, a: dict, usuario: str) -> int:
    """Consulta 5: guarda el análisis completo (solo cuando el usuario lo pide)."""
    id_ = db.execute(text("""
        INSERT INTO compensaciones.analisis
          (estudio_id, cargo_nombre, descriptor, candidatos, cargos_elegidos, nivel_codigo, creado_por, cargo_empresa_id)
        VALUES (:estudio_id, :cargo_nombre, :descriptor, CAST(:candidatos AS jsonb), :cargos, :nivel, :usuario, :cargo_empresa_id)
        RETURNING id
    """), {**a, "usuario": usuario}).scalar()
    db.commit()
    return id_


def historial(db: Session, estudio_id: int, usuario: str | None):
    """Análisis guardados del estudio, del más reciente; `usuario=None` trae todos."""
    return db.execute(text("""
        SELECT a.id, a.estudio_id, a.cargo_nombre, a.descriptor, a.candidatos,
               a.cargos_elegidos AS cargos, a.nivel_codigo AS nivel, n.nombre AS nivel_nombre,
               a.creado_por, a.created_at
        FROM compensaciones.analisis a
        JOIN compensaciones.nivel n ON n.codigo = a.nivel_codigo
        WHERE a.estudio_id = :estudio_id
          AND (CAST(:usuario AS text) IS NULL OR a.creado_por = :usuario)
        ORDER BY a.created_at DESC LIMIT 200
    """), {"estudio_id": estudio_id, "usuario": usuario}).mappings().all()


def borrar_analisis(db: Session, id_: int, usuario: str | None) -> bool:
    """Borra un análisis; `usuario=None` (admin) borra cualquiera, si no solo los propios."""
    borrado = db.execute(text("""
        DELETE FROM compensaciones.analisis
        WHERE id = :id AND (CAST(:usuario AS text) IS NULL OR creado_por = :usuario)
        RETURNING id
    """), {"id": id_, "usuario": usuario}).scalar()
    db.commit()
    return borrado is not None


def cargo_del_pais_del_estudio(db: Session, cargo_empresa_id: int, estudio_id: int) -> bool:
    """True si el cargo de la empresa existe y es del mismo país que el estudio."""
    return db.execute(text("""
        SELECT 1 FROM compensaciones.cargo_empresa ce
        JOIN compensaciones.estudio e ON e.pais = ce.pais
        WHERE ce.id = :cargo_empresa_id AND e.id = :estudio_id
    """), {"cargo_empresa_id": cargo_empresa_id, "estudio_id": estudio_id}).first() is not None


def cargos_empresa(db: Session, estudio_id: int):
    """Cargos del país del estudio + su homologación vigente (la última) + personas activas, mediana de sueldo base e ítems."""
    return db.execute(text("""
        SELECT ce.id, ce.code, ce.name,
               -- el texto cargado a mano (migración 041) le gana al de Snowflake
               coalesce(nullif(ce.description_manual, ''), ce.description) AS description,
               coalesce(nullif(ce.requirements_manual, ''), ce.requirements) AS requirements,
               -- descriptor del match: objetivos + los 10 primeros títulos CBO (solo BR)
               nullif(left(concat_ws(chr(10), coalesce(nullif(ce.description_manual, ''), nullif(ce.description, '')),
                 'Ocupación CBO: '
                 || array_to_string((string_to_array(cbo.titulos, ', '))[1:10], ', ')), 4000), '') AS descriptor,
               h.id AS analisis_id, h.cargos_elegidos AS cargos, h.nivel_codigo AS nivel,
               n.nombre AS nivel_nombre, h.creado_por, h.created_at,
               (SELECT array_agg(DISTINCT p.titulo) FROM compensaciones.puesto p
                 WHERE p.estudio_id = e.id AND p.cargo_codigo = ANY(h.cargos_elegidos)) AS titulos,
               -- descriptor Mercer de cada cargo homologado (el del nivel elegido; si no existe, otro nivel)
               (SELECT json_agg(json_build_object('codigo', x.codigo, 'titulo', x.titulo, 'descripcion', x.descripcion)
                                ORDER BY x.codigo)
                FROM (SELECT DISTINCT ON (p.cargo_codigo) p.codigo, p.titulo, p.descripcion
                      FROM compensaciones.puesto p
                      WHERE p.estudio_id = e.id AND p.cargo_codigo = ANY(h.cargos_elegidos)
                      ORDER BY p.cargo_codigo, p.nivel_codigo = h.nivel_codigo DESC) x) AS descriptores,
               hv.grado AS hay_grado, hv.puntos_total AS hay_puntos, dot.personas, dot.sueldo_mediana,
               (SELECT json_agg(json_build_object('item_id', i.id, 'nombre', i.nombre, 'tipo', i.tipo, 'forma', i.forma,
                                                  'periodicidad', i.periodicidad, 'valor', ci.valor) ORDER BY i.tipo, i.nombre)
                FROM compensaciones.cargo_item ci JOIN compensaciones.item i ON i.id = ci.item_id
                WHERE ci.cargo_empresa_id = ce.id) AS items
        FROM compensaciones.estudio e
        JOIN compensaciones.cargo_empresa ce ON ce.pais = e.pais
        LEFT JOIN LATERAL (
          SELECT a.* FROM compensaciones.analisis a
          WHERE a.estudio_id = e.id AND a.cargo_empresa_id = ce.id
          ORDER BY a.created_at DESC, a.id DESC LIMIT 1) h ON true
        LEFT JOIN compensaciones.nivel n ON n.codigo = h.nivel_codigo
        LEFT JOIN compensaciones.v_hay_vigente hv ON hv.cargo_empresa_id = ce.id
        -- personas activas y mediana mensual de su sueldo base (base interna de los ítems)
        LEFT JOIN LATERAL (
          SELECT count(*) AS personas, percentile_cont(0.5) WITHIN GROUP (ORDER BY d.base_wage) AS sueldo_mediana
          FROM compensaciones.v_dotacion d WHERE d.pais = ce.pais AND d.role_id = ce.id_origen) dot ON true
        LEFT JOIN compensaciones.cbo cbo ON ce.pais = 'BR'
          AND cbo.codigo = lpad(regexp_replace(ce.code, '[^0-9]', '', 'g'), 6, '0')
        WHERE e.id = :estudio_id
        ORDER BY ce.name
    """), {"estudio_id": estudio_id}).mappings().all()


def dotacion(db: Session, estudio_id: int):
    """Personas activas del país del estudio + homologación, mercado mensual (COMP1 ÷ factor), HAY, banda interna de su grado y último cambio de sueldo (CL)."""
    return db.execute(text("""
        SELECT d.employee_id, d.documento, d.nombre, d.cargo_buk, d.empresa, d.centro_costo, d.jefe,
               d.fecha_ingreso, d.url_picture, d.base_wage,
               ce.id AS cargo_empresa_id, ce.name AS cargo, h.cargos_elegidos AS cargos,
               h.nivel_codigo AS nivel, n.nombre AS nivel_nombre,
               hv.grado AS hay_grado, hv.puntos_total AS hay_puntos,
               b.minimo AS banda_min, b.midpoint AS banda_mid, b.maximo AS banda_max,
               m.p25 / e.factor_mensual AS p25, m.mediana / e.factor_mensual AS mediana,
               m.promedio / e.factor_mensual AS promedio, m.p75 / e.factor_mensual AS p75,
               ea.sueldo_base_anterior, ea.variacion_sueldo_pct, ea.fecha_cambio_sueldo
        FROM compensaciones.estudio e
        JOIN compensaciones.v_dotacion d ON d.pais = e.pais
        LEFT JOIN compensaciones.cargo_empresa ce ON ce.pais = d.pais AND ce.id_origen = d.role_id
        LEFT JOIN compensaciones.v_homologacion_vigente h ON h.estudio_id = e.id AND h.cargo_empresa_id = ce.id
        LEFT JOIN compensaciones.nivel n ON n.codigo = h.nivel_codigo
        -- híbrido: promedio simple; un estadístico solo si todos los cargos lo tienen (sin homologación: fila NULL).
        -- Si el cargo no tiene P25 y P75, se usa el juego completo de su(s) subfamilia(s) (core, promedio si son varias).
        LEFT JOIN LATERAL (
          SELECT x.p25, x.mediana, x.promedio, x.p75 FROM (
            SELECT v.es_core,
                   CASE WHEN count(v.p25)      = count(*) THEN avg(v.p25)      END AS p25,
                   CASE WHEN count(v.mediana)  = count(*) THEN avg(v.mediana)  END AS mediana,
                   CASE WHEN count(v.promedio) = count(*) THEN avg(v.promedio) END AS promedio,
                   CASE WHEN count(v.p75)      = count(*) THEN avg(v.p75)      END AS p75
            FROM compensaciones.v_mercado v
            WHERE v.estudio_id = e.id AND v.nivel_codigo = h.nivel_codigo AND v.medida_codigo = 'COMP1'
              AND (v.cargo_codigo = ANY(h.cargos_elegidos) AND NOT v.es_core
                   OR v.es_core AND v.subfamilia_codigo IN (
                        SELECT p.subfamilia_codigo FROM compensaciones.puesto p
                        WHERE p.estudio_id = e.id AND p.cargo_codigo = ANY(h.cargos_elegidos)))
            GROUP BY v.es_core
          ) x
          ORDER BY (x.p25 IS NOT NULL AND x.p75 IS NOT NULL) DESC, x.es_core
          LIMIT 1
        ) m ON true
        LEFT JOIN compensaciones.v_hay_vigente hv ON hv.cargo_empresa_id = ce.id
        LEFT JOIN compensaciones.banda b ON b.pais = e.pais AND b.grado = hv.grado
        -- historial: las vistas rh.* son de Chile; los id de Perú no deben cruzarse con ellas
        LEFT JOIN rh.vw_employees_anterior ea ON d.pais = 'CL' AND ea.employee_id = d.employee_id
        WHERE e.id = :estudio_id
        ORDER BY d.nombre
    """), {"estudio_id": estudio_id}).mappings().all()


def historial_persona(db: Session, estudio_id: int, employee_id: int):
    """Cambios desde 2022-06 (antes: migración a BUK) de una persona activa del país del estudio; [] si no."""
    return db.execute(text("""
        SELECT c.fecha_cambio, c.tipo_cambio, c.valor_anterior, c.valor_nuevo, c.variacion_pct
        FROM compensaciones.estudio e
        JOIN compensaciones.v_dotacion d ON d.pais = e.pais AND d.employee_id = :employee_id
        JOIN rh.vw_job_history_cambios c ON d.pais = 'CL' AND c.employee_id = d.employee_id
        WHERE e.id = :estudio_id AND c.fecha_cambio >= DATE '2022-06-01'
        ORDER BY c.fecha_cambio DESC
    """), {"estudio_id": estudio_id, "employee_id": employee_id}).mappings().all()


# ---------------------------------------------------------------- HAY
def hay_tablas(db: Session) -> dict:
    """Las 5 tablas de referencia HAY como dicts {clave: puntos}; grados como [(grado, min, max)]."""
    def q(sql):
        return db.execute(text(sql)).all()
    return {
        "kh": {tuple(r[:5]): r[5] for r in q(
            "SELECT tecnica, signo_tecnica, gestion, signo_gestion, rrhh, puntos FROM compensaciones.hay_know_how")},
        "sp_pct": {tuple(r[:3]): r[3] for r in q(
            "SELECT marco, complejidad, signo, porcentaje FROM compensaciones.hay_sp_porcentaje")},
        "sp_pts": {tuple(r[:2]): r[2] for r in q(
            "SELECT porcentaje, puntos_kh, puntos FROM compensaciones.hay_sp_puntos")},
        "resp": {tuple(r[:4]): r[4] for r in q(
            "SELECT libertad, signo, magnitud, impacto, puntos FROM compensaciones.hay_responsabilidad")},
        "grados": [tuple(r) for r in q(
            "SELECT grado, puntos_min, puntos_max FROM compensaciones.hay_grado ORDER BY puntos_min")],
    }


def guardar_hay(db: Session, h: dict, usuario: str):
    """Inserta entradas + snapshot; None si el cargo no existe."""
    fila = db.execute(text("""
        INSERT INTO compensaciones.hay_evaluacion
          (cargo_empresa_id, tecnica, signo_tecnica, gestion, signo_gestion, rrhh, marco, complejidad,
           signo_complejidad, libertad, signo_libertad, magnitud, impacto, puntos_kh, porcentaje_sp,
           puntos_sp, puntos_resp, puntos_total, grado, comentario, creado_por)
        SELECT id, :tecnica, :signo_tecnica, :gestion, :signo_gestion, :rrhh, :marco, :complejidad,
               :signo_complejidad, :libertad, :signo_libertad, :magnitud, :impacto, :puntos_kh, :porcentaje_sp,
               :puntos_sp, :puntos_resp, :puntos_total, :grado, :comentario, :usuario
        FROM compensaciones.cargo_empresa WHERE id = :cargo_empresa_id
        RETURNING *
    """), {**h, "usuario": usuario}).mappings().first()
    db.commit()
    return fila


def hay_historial(db: Session, cargo_empresa_id: int, paises: list[str] | None):
    """Evaluaciones del cargo, de la más reciente (la vigente) a la más antigua; `paises=None` sin filtro."""
    return db.execute(text("""
        SELECT h.* FROM compensaciones.hay_evaluacion h
        JOIN compensaciones.cargo_empresa ce ON ce.id = h.cargo_empresa_id
        WHERE h.cargo_empresa_id = :cargo_empresa_id
          AND (CAST(:paises AS text[]) IS NULL OR ce.pais = ANY(CAST(:paises AS text[])))
        ORDER BY h.created_at DESC, h.id DESC
    """), {"cargo_empresa_id": cargo_empresa_id, "paises": paises}).mappings().all()


# ---------------------------------------------------------------- Ítems de compensación
def items(db: Session, estudio_id: int):
    """Catálogo de ítems del país del estudio."""
    return db.execute(text("""
        SELECT i.id, i.nombre, i.tipo, i.forma, i.periodicidad, i.valor
        FROM compensaciones.item i JOIN compensaciones.estudio e ON e.pais = i.pais
        WHERE e.id = :estudio_id ORDER BY i.nombre
    """), {"estudio_id": estudio_id}).mappings().all()


def crear_item(db: Session, i: dict, usuario: str):
    """None si ya existe un ítem con ese nombre en el país."""
    fila = db.execute(text("""
        INSERT INTO compensaciones.item (pais, nombre, tipo, forma, periodicidad, valor, creado_por)
        SELECT e.pais, :nombre, :tipo, :forma, :periodicidad, :valor, :usuario
        FROM compensaciones.estudio e WHERE e.id = :estudio_id
        ON CONFLICT (pais, nombre) DO NOTHING
        RETURNING id, nombre, tipo, forma, periodicidad, valor
    """), {**i, "usuario": usuario}).mappings().first()
    db.commit()
    return fila


def editar_item(db: Session, item_id: int, i: dict):
    """Cambia tipo, forma, periodicidad y valor (no el nombre); None si no existe.
    Si cambia la forma, el valor de los cargos deja de tener sentido (ej. monto -> UF): se reemplaza por el nuevo."""
    p = {**i, "id": item_id}
    db.execute(text("""
        UPDATE compensaciones.cargo_item ci SET valor = :valor FROM compensaciones.item i
        WHERE i.id = ci.item_id AND i.id = :id AND i.forma <> :forma
    """), p)
    fila = db.execute(text("""
        UPDATE compensaciones.item SET tipo = :tipo, forma = :forma, periodicidad = :periodicidad, valor = :valor
        WHERE id = :id RETURNING id, nombre, tipo, forma, periodicidad, valor
    """), p).mappings().first()
    db.commit()
    return fila


def borrar_item(db: Session, item_id: int) -> bool:
    """Borra el ítem del catálogo y de los cargos que lo tengan."""
    db.execute(text("DELETE FROM compensaciones.cargo_item WHERE item_id = :id"), {"id": item_id})
    n = db.execute(text("DELETE FROM compensaciones.item WHERE id = :id"), {"id": item_id}).rowcount
    db.commit()
    return bool(n)


def guardar_items_cargo(db: Session, cargo_empresa_id: int, items: list[dict]) -> None:
    """Reemplaza los ítems del cargo; descarta los de otro país."""
    db.execute(text("DELETE FROM compensaciones.cargo_item WHERE cargo_empresa_id = :c"), {"c": cargo_empresa_id})
    for i in items:
        db.execute(text("""
            INSERT INTO compensaciones.cargo_item (cargo_empresa_id, item_id, valor)
            SELECT ce.id, i.id, :valor FROM compensaciones.cargo_empresa ce
            JOIN compensaciones.item i ON i.pais = ce.pais AND i.id = :item_id
            WHERE ce.id = :c
        """), {**i, "c": cargo_empresa_id})
    db.commit()
