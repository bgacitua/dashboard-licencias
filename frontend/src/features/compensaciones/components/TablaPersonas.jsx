import React, { useState } from 'react'
import { BANDA, POS, compa, decimal, posBanda, posicion } from './FichaPersona'

const anios = (p) => p.fecha_ingreso && (Date.now() - new Date(p.fecha_ingreso)) / 3.156e10

// Tabla de las personas filtradas en Dotación: clic en el encabezado ordena (asc / desc), clic en la fila abre la ficha.
export default function TablaPersonas({ lista, fmt, onFicha }) {
  const [orden, setOrden] = useState([4, -1]) // [índice de columna, 1 asc | -1 desc]: parte por sueldo de mayor a menor
  // [encabezado, valor para ordenar, texto]
  const COLS = [
    ['Nombre', (p) => p.nombre],
    ['Cargo', (p) => p.cargo ?? p.cargo_buk],
    ['Centro de costo', (p) => p.centro_costo],
    ['Grado HAY', (p) => p.hay_grado],
    ['Sueldo base', (p) => p.base_wage, (v) => fmt.format(v)],
    ['Compa-ratio', compa, decimal],
    ['Mercado', (p) => POS[posicion(p)]],
    ['Banda interna', (p) => BANDA[posBanda(p)]],
    ['Antigüedad', anios, (v) => `${v.toFixed(1).replace('.', ',')} años`],
  ]
  const [i, dir] = orden
  const val = COLS[i][1]
  const filas = [...lista].sort((a, b) => {
    const [x, y] = [val(a), val(b)]
    if (x == null || y == null) return (x == null) - (y == null) // sin dato siempre al final
    return dir * (typeof x === 'string' ? x.localeCompare(y, 'es') : x - y)
  })

  return (
    <details open className="rounded-xl border border-app-line bg-white">
      <summary className="cursor-pointer px-3 py-2 text-sm font-semibold text-app-ink">Personas <span className="font-normal text-app-muted">({lista.length})</span></summary>
      <div className="max-h-[520px] overflow-auto border-t border-app-line">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-white">
            <tr className="border-b border-app-line text-app-muted">
              {COLS.map(([t], k) => (
                <th key={t} onClick={() => setOrden([k, k === i ? -dir : 1])}
                  className="cursor-pointer select-none whitespace-nowrap px-3 py-2 font-medium hover:text-app-ink">
                  {t}{k === i && (dir === 1 ? ' ▲' : ' ▼')}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filas.map((p) => (
              <tr key={p.employee_id} onClick={() => onFicha(p)} className="cursor-pointer border-b border-app-line text-app-ink hover:bg-app-surface">
                {COLS.map(([t, v, f]) => {
                  const x = v(p)
                  return <td key={t} className="whitespace-nowrap px-3 py-1.5">{x == null ? '—' : f ? f(x) : x}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
