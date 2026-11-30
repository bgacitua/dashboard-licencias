# Módulo: Compensaciones

Benchmark de mercado (Mercer TRS) para un cargo que escribe el usuario. Los datos
viven en el schema `compensaciones` de `rh_cramer` (ver `docs/superpowers/specs/2026-10-17-compensaciones-design.md`).

## Flujo

```
GET  /api/v1/compensaciones/permisos                    -> {admin}: si el usuario es admin del módulo
GET  /api/v1/compensaciones/estudios                    -> estudios de los países del usuario (país, moneda, factor mensual)
POST /api/v1/compensaciones/match                       -> embedding + scoring GPT -> top 5 cargos Mercer
GET  /api/v1/compensaciones/niveles?estudio_id&cargos=  -> niveles comunes con datos (COMP1.promedio)
POST /api/v1/compensaciones/resultado                   -> COMP1 y COMP3_REAL de los cargos en el nivel
POST /api/v1/compensaciones/analisis                    -> guarda el análisis (botón "Guardar análisis")
GET  /api/v1/compensaciones/analisis?estudio_id         -> historial de todos (solo admin, 403)
DELETE /api/v1/compensaciones/analisis/{id}            -> borra un análisis (solo admin, 403; 404 si no existe)
GET  /api/v1/compensaciones/cargos-empresa?estudio_id     -> cargos del país del estudio + homologación (con descriptores Mercer por código) y grado HAY vigentes + n° de personas activas y mediana de su sueldo base (v_dotacion) + ítems asignados
GET  /api/v1/compensaciones/items?estudio_id            -> catálogo de ítems de compensación del país
POST /api/v1/compensaciones/items                       -> crea un ítem (solo admin; 409 si el nombre existe en el país)
PUT  /api/v1/compensaciones/items/{id}                  -> edita tipo, forma, periodicidad y valor (solo admin; no el nombre; si cambia la forma, reemplaza el valor en los cargos)
DELETE /api/v1/compensaciones/items/{id}                -> borra el ítem del catálogo y de los cargos (solo admin)
PUT  /api/v1/compensaciones/cargos-empresa/{id}/items   -> reemplaza los ítems del cargo (solo admin; descarta los de otro país)
GET  /api/v1/compensaciones/hay/opciones                 -> combinaciones válidas de Know-How, Solución y Responsabilidad
POST /api/v1/compensaciones/hay/calcular                 -> puntos por factor, total y grado (no escribe)
POST /api/v1/compensaciones/hay/evaluacion               -> guarda la evaluación de un cargo (solo admin; recalcula en el servidor)
GET  /api/v1/compensaciones/hay/evaluacion?cargo_empresa_id -> historial HAY del cargo (solo admin; la primera es la vigente)
GET  /api/v1/compensaciones/dotacion?estudio_id          -> personas activas del país con mercado mensual, HAY y último cambio de sueldo (solo admin)
GET  /api/v1/compensaciones/dotacion/historial?estudio_id&employee_id -> cambios desde 2022-06 (solo admin; solo CL; [] si no hay)
```

`POST /analisis` es solo admin (403); con `cargo_empresa_id` (homologación) el cargo debe ser del país del estudio (400).
Vigente = el último análisis por (estudio, cargo). `compensaciones.cargo_empresa` la llena n8n desde Snowflake (upsert, no borra).
El descriptor que va al match es `description` + los 10 primeros títulos CBO del cargo (solo BR: `code` = código CBO, tabla `compensaciones.cbo`, migración 035).
`description_manual` / `requirements_manual` (migración 041, `carga_compensaciones.py descriptores <excel>`) le ganan a `description` / `requirements` de Snowflake; n8n no las toca.

## Evaluación HAY

Calculadora HAY (`Calculadora.xlsx`) llevada al módulo (diseño: `docs/superpowers/specs/2026-10-19-compensaciones-niveles-hay-design.md`).
Las 5 tablas de referencia (`hay_know_how`, `hay_sp_porcentaje`, `hay_sp_puntos`, `hay_responsabilidad`, `hay_grado`)
son las mismas para CL, PE y BR y las carga `carga_hay.py referencias`, fuera del repo. El backend las lee una vez y
las deja en memoria: **tras recargarlas, reiniciar el backend**. Cada evaluación guarda las entradas y un snapshot del
resultado en `hay_evaluacion`; vigente = la última por cargo (`v_hay_vigente`). La carga inicial desde el Excel queda
con `origen='excel'`.

## Ítems de compensación

Bonos, movilización, etc. por cargo (migración 044; diseño: `claude/diseno_items_compensacion_v1.md` del proyecto).
Catálogo por país en `compensaciones.item` (tipo garantizado → COMP2, variable → COMP3; forma monto o n° de sueldos;
periodicidad mensual o anual; en Chile también forma UF, migración 045, con `uf_value` de `calculadora.country_config`
(pais = 'chile', la actualiza n8n) que llega en `/estudios` como `uf`; y forma gratificación, migración 046: art. 50,
min(25% × mediana base, GRATIFICACION_MAX_IMM × SUELDO_MINIMO / 12) mensual, con `tasas` de la misma fila y la función
`gratificacionChile` de `features/calculadora/lib/calculations.js`) y asignación con valor propio en `cargo_item`. En el Detalle del cargo se comparan,
en anual: base vs COMP1, base + garantizados vs COMP2 y total vs COMP3_REAL. Base = mediana mensual del sueldo base
de las personas activas del cargo × factor mensual. Mercado: híbrido o cargo; si no tiene promedio, la subfamilia.

## Dotación

Pestaña con la dotación activa (`v_dotacion`, migración 038) frente al mercado (diseño: `docs/superpowers/specs/2026-11-01-compensaciones-dotacion-design.md`).
Cruce: persona → `role_id` → `cargo_empresa` → homologación vigente (`v_homologacion_vigente`) → `v_mercado` COMP1 ÷ factor
+ `v_hay_vigente` + (CL) `rh.vw_employees_anterior`. Filtros, KPIs, compa-ratio y cuartil se calculan en el navegador.
Si el cargo (o híbrido) no tiene P25 y P75 en el nivel, se usa el juego completo (P25, mediana, promedio, P75) de su
subfamilia (core `.000`, promedio simple si son varias); no se marca en pantalla.
**`rh.vw_employees_anterior` y `rh.vw_job_history_cambios` las mantiene el ETL (`create.py`), no el repo.**
Brasil (migración 043): `v_dotacion` lee `compensaciones.nomina_br`, que llena n8n desde Snowflake
(`landing.memphis_brasil.funcionarios`, solo `VINCULO_EMPREG = 1`; sueldo = `VLR_SALARIO_NORMAL`) con upsert por `chave`.
No borra: los desvinculados quedan con `dt_deslig` y la vista los excluye. Sin empresa, centro de costo, jefe, foto ni historial.

Bandas internas (tabla `banda`, migración 040; reemplaza la vista en vivo `v_banda` de la 039): una fila por país y
grado HAY con mínimo, midpoint y máximo mensuales, copiados de la "Tabla Ajustada" de la hoja `bandas` del Excel del
país con `carga_bandas.py` (fuera del repo). **No cambian con la dotación**: solo al volver a cargarlas.
Llegan en `/dotacion` como `banda_min/mid/max`; el gráfico las dibuja como franjas por grado
(colorear por mercado o por banda) y la ficha muestra la posición y el compa-ratio interno.

## Acceso

Se maneja en la tabla `compensaciones.acceso` (migración 036), una fila por username:
`admin = true` ve todos los países, homologa, usa la cola masiva, guarda análisis
y ve Historial y Dotación; `admin = false` solo usa Buscar cargo (sin guardar) y
Cargos empresa en lectura (sin la calculadora HAY), en los países de `paises`. Sin fila no ve estudios.
Un estudio de otro país responde 404. Los cambios rigen sin reiniciar.
`lector = true` (migración 042, con `admin = false`) ve todas las pestañas (Historial, Dotación, calculadora HAY) de sus `paises`, pero sin guardar ni borrar: no ve la cola masiva, Editar ni los botones de guardar, y los endpoints de escritura le responden 403.

Solo `POST /analisis`, `DELETE /analisis/{id}`, `POST /hay/evaluacion`, `POST/PUT/DELETE /items` y `PUT /cargos-empresa/{id}/items` escriben en BD: probar cargos y niveles no deja registros.
Al abrir un análisis del historial el resultado se recalcula con el estudio.

El país, la moneda y el factor mensual salen de `compensaciones.estudio`: no hay
ramas por país. Un país aparece apenas se cargan su estudio y sus vectores.

## Regla de acoplamiento

Este paquete importa de la plataforma **solo**:

| Import | Para qué |
|---|---|
| `app.core.security.require_module` | Autorización del router |
| `app.core.security.get_current_active_user` | `creado_por` del análisis y acceso |
| `app.db.deps.get_db` | Sesión SQLAlchemy contra PostgreSQL |
| `app.core.logging_config.logger` | Logs |

Borrar la carpeta y el bloque final de `app/api/v1/api.py` desinstala el módulo.

## Flag

`COMPENSACIONES_ENABLED=false` por defecto. Apagado, el paquete no se importa y
`/api/v1/compensaciones/*` no existe.

## Variables de entorno (`backend/.env`)

```
COMPENSACIONES_ENABLED=true
COMPENSACIONES_OPENAI_API_KEY=sk-...
```

Opcionales: `COMPENSACIONES_MODELO_EMBEDDING`, `_MODELO_GPT`, `_UMBRAL` (0.5),
`_CANDIDATOS` (25), `_MOSTRAR` (5), `_TIMEOUT` (30 s). El backend necesita salida
HTTPS a `api.openai.com`.

## Migración

```
psql -d rh_cramer -f backend/migrations/033_create_compensaciones_module.sql
psql -d rh_cramer -f backend/migrations/034_cargo_empresa.sql
psql -d rh_cramer -f backend/migrations/035_cbo.sql
psql -d rh_cramer -f backend/migrations/036_acceso.sql
psql -d rh_cramer -f backend/migrations/037_compensaciones_hay.sql
psql -d rh_cramer -f backend/migrations/038_dotacion.sql
psql -d rh_cramer -f backend/migrations/039_bandas.sql
psql -d rh_cramer -f backend/migrations/040_bandas_fijas.sql
psql -d rh_cramer -f backend/migrations/041_descriptor_manual.sql
psql -d rh_cramer -f backend/migrations/042_acceso_lector.sql
psql -d rh_cramer -f backend/migrations/043_nomina_br.sql
psql -d rh_cramer -f backend/migrations/044_items_cargo.sql
psql -d rh_cramer -f backend/migrations/045_items_uf.sql
psql -d rh_cramer -f backend/migrations/046_items_gratificacion.sql
```

Idempotente. Crea el schema si falta, deja intactos los datos y da de alta el
módulo en `app.modulos` (y `app.rol_modulos` para `admin`). Falta asignarlo a los
demás perfiles desde el panel de administración. Los estudios y vectores se cargan
con `carga_compensaciones.py`, fuera del repo.

## Decisiones

- **Sin reintentos a OpenAI.** Si falla el embedding, 502. Si falla el scoring,
  el score es similitud × 100 y la respuesta trae `fuente="coseno"`.
- **El análisis se guarda solo con el botón**: un `INSERT` con cargo, descriptor,
  candidatos mostrados, cargos elegidos y nivel. Guardar dos veces crea dos filas.
- **Un dato suprimido por Mercer es NULL**, nunca 0. El híbrido muestra un
  estadístico solo si todos los cargos elegidos lo tienen.

## Self-check

```
python -m tests.test_compensaciones
```
