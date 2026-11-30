import axios from 'axios'

const BASE = '/api/v1/compensaciones'

export const getPermisos = () => axios.get(`${BASE}/permisos`).then((r) => r.data)

export const getEstudios = () => axios.get(`${BASE}/estudios`).then((r) => r.data)

export const postMatch = (body) => axios.post(`${BASE}/match`, body).then((r) => r.data)

// cargos=A&cargos=B (sin corchetes), como espera FastAPI
export const getNiveles = (estudio_id, cargos) =>
  axios
    .get(`${BASE}/niveles`, { params: { estudio_id, cargos }, paramsSerializer: { indexes: null } })
    .then((r) => r.data)

export const postResultado = (body) => axios.post(`${BASE}/resultado`, body).then((r) => r.data)

export const postAnalisis = (body) => axios.post(`${BASE}/analisis`, body).then((r) => r.data)

export const deleteAnalisis = (id) => axios.delete(`${BASE}/analisis/${id}`)

export const getHistorial = (estudio_id) =>
  axios.get(`${BASE}/analisis`, { params: { estudio_id } }).then((r) => r.data)

export const getCargosEmpresa = (estudio_id) =>
  axios.get(`${BASE}/cargos-empresa`, { params: { estudio_id } }).then((r) => r.data)

// ---- HAY
export const getHayOpciones = () => axios.get(`${BASE}/hay/opciones`).then((r) => r.data)

export const postHayCalcular = (body) => axios.post(`${BASE}/hay/calcular`, body).then((r) => r.data)

export const postHayEvaluacion = (body) => axios.post(`${BASE}/hay/evaluacion`, body).then((r) => r.data)

export const getHayHistorial = (cargo_empresa_id) =>
  axios.get(`${BASE}/hay/evaluacion`, { params: { cargo_empresa_id } }).then((r) => r.data)

// ---- Dotación
export const getDotacion = (estudio_id) =>
  axios.get(`${BASE}/dotacion`, { params: { estudio_id } }).then((r) => r.data)

export const getHistorialPersona = (estudio_id, employee_id) =>
  axios.get(`${BASE}/dotacion/historial`, { params: { estudio_id, employee_id } }).then((r) => r.data)

// ---- Ítems de compensación
export const getItems = (estudio_id) => axios.get(`${BASE}/items`, { params: { estudio_id } }).then((r) => r.data)

export const postItem = (body) => axios.post(`${BASE}/items`, body).then((r) => r.data)

export const putItem = (id, body) => axios.put(`${BASE}/items/${id}`, body).then((r) => r.data)

export const deleteItem = (id) => axios.delete(`${BASE}/items/${id}`)

export const putItemsCargo = (cargo_empresa_id, items) => axios.put(`${BASE}/cargos-empresa/${cargo_empresa_id}/items`, items)
