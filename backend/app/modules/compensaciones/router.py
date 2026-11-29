"""Router del módulo de compensaciones.

Contrato con la plataforma — este módulo importa de fuera de su carpeta:

    app.core.security.require_module          -> autorización
    app.core.security.get_current_active_user -> autoría y acceso
    app.db.deps.get_db                        -> sesión PostgreSQL
    app.core.logging_config.logger            -> logs

Cualquier import adicional hacia `app.*` es acoplamiento: revisarlo antes de
agregarlo.
"""
import json
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_active_user, require_module
from app.db.deps import get_db

from . import repository as repo
from . import service
from .schemas import (Analisis, AnalisisIn, CambioOut, CargoEmpresaOut, Estudio, HayEntradas, HayEvaluacion,
                      HayEvaluacionIn, HayResultado, Item, ItemCargoIn, ItemIn, MatchIn, MatchOut, Nivel, PersonaOut,
                      ResultadoIn, ResultadoOut)

router = APIRouter(dependencies=[Depends(require_module("compensaciones"))])

Db = Annotated[Session, Depends(get_db)]


class Acceso(NamedTuple):
    username: str
    admin: bool
    paises: list[str] | None  # None = todos (admin)
    lector: bool = False  # ve todas las pestañas de sus países, sin editar


def _acceso(db: Db, usuario=Depends(get_current_active_user)) -> Acceso:
    """Según compensaciones.acceso: admin ve todos los países; el resto, sus `paises`; sin fila, ninguno."""
    r = repo.acceso(db, usuario.username)
    if r and r["admin"]:
        return Acceso(usuario.username, True, None)
    return Acceso(usuario.username, False, list(r["paises"]) if r else [], bool(r and r["lector"]))


Acc = Annotated[Acceso, Depends(_acceso)]


def _permitir(db: Session, acc: Acceso, estudio_id: int) -> None:
    """404 si el estudio es de un país sin acceso (no se revela que existe)."""
    if acc.paises is not None:
        e = repo.get_estudio(db, estudio_id)
        if not e or e["pais"] not in acc.paises:
            raise HTTPException(404, "Estudio no encontrado")


def _lectura(db: Session, acc: Acceso, estudio_id: int) -> None:
    """Admin o lector; el lector solo en los países de su acceso."""
    if not (acc.admin or acc.lector):
        raise HTTPException(403, "Solo un administrador del módulo")
    _permitir(db, acc, estudio_id)


def _solo_admin(acc: Acceso) -> None:
    """Historial, Dotación, guardar análisis y la evaluación HAY son solo del admin del módulo."""
    if not acc.admin:
        raise HTTPException(403, "Solo un administrador del módulo")


@router.get("/permisos")
def permisos(acc: Acc):
    return {"admin": acc.admin, "lector": acc.lector}


@router.get("/estudios", response_model=list[Estudio])
def estudios(db: Db, acc: Acc):
    return repo.estudios(db, acc.paises)


@router.post("/match", response_model=MatchOut)
def match(body: MatchIn, db: Db, acc: Acc):
    _permitir(db, acc, body.estudio_id)
    return service.match(db, body.estudio_id, body.cargo_nombre, body.descriptor)


@router.get("/niveles", response_model=list[Nivel])
def niveles(db: Db, acc: Acc, estudio_id: int, cargos: Annotated[list[str], Query(min_length=1)]):
    _permitir(db, acc, estudio_id)
    return repo.niveles(db, estudio_id, cargos)


@router.post("/resultado", response_model=ResultadoOut)
def resultado(body: ResultadoIn, db: Db, acc: Acc):
    _permitir(db, acc, body.estudio_id)
    return service.resultado(db, body.estudio_id, body.cargos, body.nivel)


@router.get("/cargos-empresa", response_model=list[CargoEmpresaOut])
def cargos_empresa(estudio_id: int, db: Db, acc: Acc):
    _permitir(db, acc, estudio_id)
    return service.cargos_empresa(db, estudio_id)


@router.get("/items", response_model=list[Item])
def items(estudio_id: int, db: Db, acc: Acc):
    _permitir(db, acc, estudio_id)
    return repo.items(db, estudio_id)


@router.post("/items", response_model=Item)
def crear_item(body: ItemIn, db: Db, acc: Acc):
    _solo_admin(acc)
    fila = repo.crear_item(db, {**body.model_dump(), "nombre": body.nombre.strip()}, acc.username)
    if not fila:
        raise HTTPException(409, "Ya existe un ítem con ese nombre en el país (o el estudio no existe)")
    return fila


@router.put("/items/{item_id}", response_model=Item)
def editar_item(item_id: int, body: ItemIn, db: Db, acc: Acc):
    """Solo admin. El nombre no cambia; el cambio rige en todos los cargos que lo tienen."""
    _solo_admin(acc)
    fila = repo.editar_item(db, item_id, body.model_dump(include={"tipo", "forma", "periodicidad", "valor"}))
    if not fila:
        raise HTTPException(404, "Ítem no encontrado")
    return fila


@router.delete("/items/{item_id}", status_code=204)
def borrar_item(item_id: int, db: Db, acc: Acc):
    """Solo admin. También lo quita de los cargos."""
    _solo_admin(acc)
    if not repo.borrar_item(db, item_id):
        raise HTTPException(404, "Ítem no encontrado")


@router.put("/cargos-empresa/{cargo_empresa_id}/items", status_code=204)
def guardar_items_cargo(cargo_empresa_id: int, body: list[ItemCargoIn], db: Db, acc: Acc):
    """Reemplaza los ítems del cargo (solo admin)."""
    _solo_admin(acc)
    repo.guardar_items_cargo(db, cargo_empresa_id, [i.model_dump() for i in body])


@router.get("/dotacion", response_model=list[PersonaOut])
def dotacion(estudio_id: int, db: Db, acc: Acc):
    _lectura(db, acc, estudio_id)
    return service.dotacion(db, estudio_id)


@router.get("/dotacion/historial", response_model=list[CambioOut])
def historial_persona(estudio_id: int, employee_id: int, db: Db, acc: Acc):
    """[] si la persona no tiene cambios o no es de la dotación del país del estudio."""
    _lectura(db, acc, estudio_id)
    return repo.historial_persona(db, estudio_id, employee_id)


@router.post("/analisis")
def guardar(body: AnalisisIn, db: Db, acc: Acc):
    """Con `cargo_empresa_id` es una homologación: el cargo debe ser del país del estudio."""
    _solo_admin(acc)
    if body.cargo_empresa_id is not None and not repo.cargo_del_pais_del_estudio(db, body.cargo_empresa_id, body.estudio_id):
        raise HTTPException(400, "El cargo de la empresa no corresponde al país del estudio")
    a = body.model_dump(exclude={"candidatos"})
    a["candidatos"] = json.dumps([c.model_dump() for c in body.candidatos])
    return {"id": repo.guardar_analisis(db, a, acc.username)}


@router.get("/analisis", response_model=list[Analisis])
def historial(estudio_id: int, db: Db, acc: Acc):
    _lectura(db, acc, estudio_id)
    return repo.historial(db, estudio_id, None)


@router.delete("/analisis/{analisis_id}", status_code=204)
def borrar(analisis_id: int, db: Db, acc: Acc):
    _solo_admin(acc)
    if not repo.borrar_analisis(db, analisis_id, None):
        raise HTTPException(404, "Análisis no encontrado")


@router.get("/hay/opciones")
def hay_opciones(db: Db):
    """Combinaciones válidas por bloque, para deshabilitar opciones en los selectores."""
    t = service.tablas_hay(db)
    return {"know_how": list(t["kh"]), "solucion": list(t["sp_pct"]), "responsabilidad": list(t["resp"])}


@router.post("/hay/calcular", response_model=HayResultado)
def hay_calcular(body: HayEntradas, db: Db):
    return service.calcular_hay(body.model_dump(), service.tablas_hay(db))


@router.post("/hay/evaluacion", response_model=HayEvaluacion)
def hay_guardar(body: HayEvaluacionIn, db: Db, acc: Acc):
    """Solo admin. El resultado se recalcula aquí: no se confía en el cliente."""
    if not acc.admin:
        raise HTTPException(403, "Solo un administrador puede guardar evaluaciones HAY")
    h = body.model_dump()
    fila = repo.guardar_hay(db, {**h, **service.calcular_hay(h, service.tablas_hay(db))}, acc.username)
    if not fila:
        raise HTTPException(404, "Cargo no encontrado")
    return fila


@router.get("/hay/evaluacion", response_model=list[HayEvaluacion])
def hay_historial(cargo_empresa_id: int, db: Db, acc: Acc):
    """Historial del cargo (la primera es la vigente). Admin o lector (filtrado por sus países)."""
    if not (acc.admin or acc.lector):
        raise HTTPException(403, "Solo un administrador del módulo")
    return repo.hay_historial(db, cargo_empresa_id, acc.paises)
