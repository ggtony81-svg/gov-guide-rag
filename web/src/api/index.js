import http from './http'

// ---------- 群众端 ----------
export const getMeta = () => http.get('/meta')
export const listItems = (params) => http.get('/items', { params })
export const getItem = (name) => http.get(`/items/${encodeURIComponent(name)}`)
export const listNotices = (params) => http.get('/notices', { params })
export const getNotice = (id) => http.get(`/notices/${id}`)
export const search = (q) => http.get('/search', { params: { q } })
export const ask = (query, useCache = true) =>
  http.post('/ask', { query, use_cache: useCache })
export const guide = (query, topN = 3) => http.post('/guide', { query, top_n: topN })
export const getMaterials = (name) => http.get(`/items/${encodeURIComponent(name)}/materials`)
export const checkMaterials = (item, owned) => http.post('/materials/check', { item, owned })
export const exportMaterialsUrl = (name, owned) =>
  `/api/items/${encodeURIComponent(name)}/materials/export?owned=${encodeURIComponent((owned || []).join(','))}`

// ---------- 登录 ----------
export const login = (username, password) => http.post('/auth/login', { username, password })
export const logout = () => http.post('/auth/logout')

// ---------- 导办员 ----------
export const agentQuestions = () => http.get('/agent/questions')
export const agentAnswer = (payload) => http.post('/agent/answer', payload)
export const agentSample = (n = 5) => http.get('/agent/sample', { params: { n } })
export const agentCheck = (logId, result) => http.post('/agent/check', { log_id: logId, result })
export const agentStats = () => http.get('/agent/stats')
export const agentRecords = (params) => http.get('/agent/records', { params })

// ---------- 管理员 ----------
export const adminItems = (params) => http.get('/admin/items', { params })
export const adminUpdateItem = (id, data) => http.put(`/admin/items/${id}`, data)
export const adminAliases = () => http.get('/admin/aliases')
export const adminUpsertAlias = (term, expansions) => http.post('/admin/aliases', { term, expansions })
export const adminDeleteAlias = (term) => http.delete(`/admin/aliases/${encodeURIComponent(term)}`)
export const adminReindex = () => http.post('/admin/reindex')
export const adminImport = () => http.post('/admin/import')
export const adminNotices = () => http.get('/admin/notices')
export const adminCreateNotice = (data) => http.post('/admin/notices', data)
export const adminUpdateNotice = (id, data) => http.put(`/admin/notices/${id}`, data)
export const adminOfflineNotice = (id) => http.post(`/admin/notices/${id}/offline`)
export const adminOnlineNotice = (id) => http.post(`/admin/notices/${id}/online`)
export const adminLogs = (params) => http.get('/admin/logs', { params })
export const adminMetrics = () => http.get('/admin/metrics')
export const adminHealth = () => http.get('/admin/health')
export const adminSelftest = () => http.get('/admin/selftest')
export const adminDebug = (q) => http.get('/admin/debug', { params: { q } })