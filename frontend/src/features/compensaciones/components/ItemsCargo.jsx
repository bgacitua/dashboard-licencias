import React, { useEffect, useState } from 'react'
import { deleteItem, getItems, postItem, putItem, putItemsCargo } from '../services/compensaciones'
import { LOCALE } from './PasoResultado'
import { gratificacionChile } from '../../calculadora/lib/calculations'

const NUEVO = { tipo: 'garantizado', forma: 'monto', periodicidad: 'mensual', valor: '' }
const UNIDAD = { sueldos: ' sueldos', uf: ' UF' }
const ESCALONES = [['Sueldo base', 'COMP1'], ['+ Garantizados', 'COMP2'], ['+ Variables (total)', 'COMP3_REAL']]
const campos = ({ tipo, forma, periodicidad, valor }) => ({ tipo, forma, periodicidad, valor })
const ctl = 'rounded-lg border border-app-line bg-white px-2 py-1 text-xs text-app-ink'
const th = 'px-3 py-1.5 font-medium'

// Ítems del cargo (bonos, movilización…) sumados al sueldo base y comparados con COMP1 / COMP2 / COMP3_REAL (anual).
// Base interna = mediana mensual del sueldo base de las personas activas del cargo; UF y gratificación (art. 50) con datos de calculadora (CL). Solo el admin edita.
// Al escribir el nombre de un ítem del catálogo se cargan sus datos para editarlo o eliminarlo (rige en todos los cargos).
export default function ItemsCargo({ c, estudio, mercado, editable, onGuardado }) {
  const [items, setItems] = useState(c.items || [])
  const [catalogo, setCatalogo] = useState([])
  const [q, setQ] = useState('')
  const [nuevo, setNuevo] = useState(NUEVO)
  const [sucio, setSucio] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (editable) getItems(estudio.id).then(setCatalogo).catch(() => setError('No se pudo cargar el catálogo de ítems.'))
  }, [estudio.id, editable])

  const fmt = new Intl.NumberFormat(LOCALE[estudio.pais], { style: 'currency', currency: estudio.moneda, maximumFractionDigits: 0 })
  const base = c.sueldo_mediana
  const opciones = [['tipo', ['garantizado', 'variable']], ['forma', ['monto', 'sueldos', ...(estudio.uf ? ['uf'] : []), ...(estudio.tasas ? ['gratificacion'] : [])]], ['periodicidad', ['mensual', 'anual']]]
  const unidad = { sueldos: base, uf: estudio.uf }
  const grat = base == null || !estudio.tasas ? NaN : gratificacionChile(base, estudio.tasas) // mensual
  const anual = (i) => i.forma === 'gratificacion' ? 12 * grat : Number(i.valor) * (i.forma in unidad ? unidad[i.forma] ?? NaN : 1) * (i.periodicidad === 'mensual' ? 12 : 1)
  const suma = (tipo) => items.filter((i) => i.tipo === tipo).reduce((n, i) => n + anual(i), 0)
  const b = base == null ? null : base * estudio.factor_mensual
  const interno = b == null ? [] : [b, b + suma('garantizado'), b + suma('garantizado') + suma('variable')]
  const encontrado = catalogo.find((i) => i.nombre.toLowerCase() === q.trim().toLowerCase())
  const cambiar = (l) => { setItems(l); setSucio(true) }
  const pedir = (p, ok) => { setError(''); p.then(ok).catch((e) => setError(e.response?.data?.detail || 'No se pudo completar la acción.')) }
  const buscar = (v) => {
    const i = catalogo.find((x) => x.nombre.toLowerCase() === v.trim().toLowerCase())
    if (i || encontrado) setNuevo(i ? campos(i) : NUEVO)
    setQ(v)
  }
  const limpiar = () => { setQ(''); setNuevo(NUEVO) }

  const agregar = async () => {
    setError('')
    try {
      const i = encontrado || (await postItem({ estudio_id: estudio.id, nombre: q.trim(), ...nuevo, valor: Number(nuevo.valor) }))
      if (!encontrado) setCatalogo((l) => [...l, i])
      const { id, ...resto } = i
      if (!items.some((x) => x.item_id === id)) cambiar([...items, { item_id: id, ...resto }])
      limpiar()
    } catch (e) {
      setError(e.response?.data?.detail || 'No se pudo crear el ítem.')
    }
  }

  const guardar = () =>
    pedir(putItemsCargo(c.id, items.map(({ item_id, valor }) => ({ item_id, valor: Number(valor) }))), () => { setSucio(false); onGuardado() })

  const editar = () =>
    pedir(putItem(encontrado.id, { estudio_id: estudio.id, nombre: encontrado.nombre, ...nuevo, valor: Number(nuevo.valor) }), (i) => {
      setCatalogo((l) => l.map((x) => (x.id === i.id ? i : x)))
      // si cambió la forma, el backend también reemplazó el valor en los cargos
      setItems((l) => l.map((x) => (x.item_id === i.id ? { ...x, ...campos(i), valor: x.forma === i.forma ? x.valor : i.valor } : x)))
      onGuardado()
    })

  const eliminar = () =>
    window.confirm(`¿Eliminar "${encontrado.nombre}" del catálogo? También se quita de los cargos que lo tienen.`) &&
    pedir(deleteItem(encontrado.id), () => {
      setCatalogo((l) => l.filter((x) => x.id !== encontrado.id))
      setItems((l) => l.filter((x) => x.item_id !== encontrado.id))
      limpiar()
      onGuardado()
    })

  return (
    <div className="space-y-3 rounded-lg border border-app-line bg-white p-3 text-xs">
      <p className="text-app-muted">
        Base: mediana del sueldo base de {c.personas} pers. activas ={' '}
        <b className="text-app-ink">{base == null ? 's/d' : `${fmt.format(base)} mensual`}</b>
        {estudio.uf && <> · UF <b className="text-app-ink">{fmt.format(estudio.uf)}</b></>}
        {Number.isFinite(grat) && <> · Gratificación art. 50 <b className="text-app-ink">{fmt.format(grat)} mensual</b></>}
      </p>

      {items.length > 0 && (
        <table className="min-w-full">
          <thead className="text-left uppercase tracking-wide text-app-muted">
            <tr><th className={th}>Ítem</th><th className={th}>Tipo</th><th className={th}>Valor</th><th className={`${th} text-right`}>Anual</th>{editable && <th />}</tr>
          </thead>
          <tbody className="divide-y divide-app-line">
            {items.map((i) => (
              <tr key={i.item_id}>
                <td className="px-3 py-1.5 text-app-ink">{i.nombre}</td>
                <td className="px-3 py-1.5">{i.tipo}</td>
                <td className="px-3 py-1.5">
                  {i.forma === 'gratificacion' ? 'art. 50' : editable ? (
                    <input type="number" min="0" step="any" value={i.valor} className={`${ctl} w-28`}
                      onChange={(e) => cambiar(items.map((x) => (x.item_id === i.item_id ? { ...x, valor: e.target.value } : x)))} />
                  ) : UNIDAD[i.forma] ? `${i.valor}${UNIDAD[i.forma]}` : fmt.format(i.valor)}
                  {editable && UNIDAD[i.forma]} <span className="text-app-muted">{i.forma === 'gratificacion' ? `25% con tope ${estudio.tasas?.GRATIFICACION_MAX_IMM} IMM` : i.periodicidad}</span>
                </td>
                <td className="px-3 py-1.5 text-right">{Number.isFinite(anual(i)) ? fmt.format(anual(i)) : 's/d'}</td>
                {editable && (
                  <td className="px-3 py-1.5 text-right">
                    <button type="button" onClick={() => cambiar(items.filter((x) => x.item_id !== i.item_id))} className="text-app-muted hover:text-red-600">✕</button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {!items.length && <p className="text-app-muted">Sin ítems asignados.</p>}

      {editable && (
        <div className="flex flex-wrap items-center gap-2">
          <input list={`items-${c.id}`} value={q} onChange={(e) => buscar(e.target.value)} placeholder="Buscar o crear ítem" className={`${ctl} w-56`} />
          <datalist id={`items-${c.id}`}>{catalogo.map((i) => <option key={i.id} value={i.nombre} />)}</datalist>
          {/* gratificación: sin valor ni periodicidad (se guarda 1, mensual) */}
          {q.trim() && opciones.filter(([k]) => !(k === 'periodicidad' && nuevo.forma === 'gratificacion')).map(([k, valores]) => (
            <select key={k} value={nuevo[k]} className={ctl}
              onChange={(e) => setNuevo({ ...nuevo, [k]: e.target.value, ...(e.target.value === 'gratificacion' && { periodicidad: 'mensual', valor: 1 }) })}>
              {valores.map((v) => <option key={v} value={v}>{v}</option>)}
            </select>
          ))}
          {q.trim() && nuevo.forma !== 'gratificacion' && (
            <input type="number" min="0" step="any" value={nuevo.valor} onChange={(e) => setNuevo({ ...nuevo, valor: e.target.value })}
              placeholder={{ sueldos: 'N° sueldos', uf: 'UF' }[nuevo.forma] || 'Monto'} className={`${ctl} w-28`} />
          )}
          <button type="button" onClick={agregar} disabled={!q.trim() || (!encontrado && nuevo.valor === '')}
            className="rounded-lg border border-app-line px-3 py-1 font-medium text-app-ink hover:border-app-ink disabled:opacity-40">
            {encontrado || !q.trim() ? 'Agregar' : 'Crear y agregar'}
          </button>
          {encontrado && (
            <>
              <button type="button" onClick={editar} disabled={nuevo.valor === ''} title="Guarda tipo, forma, periodicidad y valor en el catálogo (todos los cargos)"
                className="rounded-lg border border-app-line px-3 py-1 font-medium text-app-ink hover:border-app-ink disabled:opacity-40">
                Guardar ítem
              </button>
              <button type="button" onClick={eliminar} className="rounded-lg border border-app-line px-3 py-1 font-medium text-red-600 hover:border-red-600">
                Eliminar ítem
              </button>
            </>
          )}
          <button type="button" onClick={guardar} disabled={!sucio}
            className="ml-auto rounded-lg bg-app-brand px-3 py-1 font-medium text-white disabled:opacity-40">
            Guardar
          </button>
        </div>
      )}
      {error && <p className="text-red-600">{error}</p>}

      {!mercado ? (
        <p className="text-app-muted">{c.cargos ? 'Cargando mercado…' : 'Sin homologación: no hay mercado para comparar.'}</p>
      ) : (
        <table className="min-w-full">
          <thead className="text-left uppercase tracking-wide text-app-muted">
            <tr><th className={th}>Anual</th><th className={`${th} text-right`}>Interno</th><th className={`${th} text-right`}>P25</th>
              <th className={`${th} text-right`}>Mediana</th><th className={`${th} text-right`}>P75</th><th className={`${th} text-right`}>% mediana</th></tr>
          </thead>
          <tbody className="divide-y divide-app-line">
            {ESCALONES.map(([nombre, medida], k) => {
              const f = mercado(medida)
              const v = interno[k]
              return (
                <tr key={medida}>
                  <td className="px-3 py-1.5 text-app-ink">{nombre} <span className="text-app-muted">{medida} · {f?.titulo ?? 's/d'}</span></td>
                  <td className="px-3 py-1.5 text-right font-semibold">{v == null ? 's/d' : fmt.format(v)}</td>
                  {['p25', 'mediana', 'p75'].map((s) => <td key={s} className="px-3 py-1.5 text-right">{f?.[s] == null ? 's/d' : fmt.format(f[s])}</td>)}
                  <td className="px-3 py-1.5 text-right">{v == null || !f?.mediana ? 's/d' : `${Math.round((100 * v) / f.mediana)}%`}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </div>
  )
}
