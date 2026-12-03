import axios from 'axios'
import { ElMessage } from 'element-plus'
import { auth, clearSession } from '../stores/auth'

// 统一出口：页面里不写 axios，只调 api/index.js 里的函数
const http = axios.create({ baseURL: '/api', timeout: 180000 })

http.interceptors.request.use((cfg) => {
  if (auth.token) cfg.headers['X-Token'] = auth.token
  return cfg
})

http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const detail = err.response?.data?.detail || err.message || '请求失败'
    if (err.response?.status === 401 && auth.token) {
      clearSession()
      ElMessage.warning('登录已过期或已退出，请重新登录')
      const back = encodeURIComponent(location.pathname + location.search)
      if (location.pathname !== '/login') location.href = '/login?redirect=' + back
    } else {
      ElMessage.error(detail)
    }
    return Promise.reject(err)
  }
)

export default http