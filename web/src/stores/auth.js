import { reactive } from 'vue'

// 登录态放 localStorage：刷新页面不用重新登录。
// token 存在后端内存里，后端重启后这里会自动失效并跳回登录页。
const saved = JSON.parse(localStorage.getItem('gov_session') || 'null') || {}

export const auth = reactive({
  token: saved.token || '',
  username: saved.username || '',
  role: saved.role || ''
})

export function setSession(data) {
  auth.token = data.token
  auth.username = data.username
  auth.role = data.role
  localStorage.setItem('gov_session', JSON.stringify(data))
}

export function clearSession() {
  auth.token = ''
  auth.username = ''
  auth.role = ''
  localStorage.removeItem('gov_session')
}

export const isLoggedIn = () => Boolean(auth.token)
export const homeOf = (role) => (role === '管理员' ? '/admin' : '/agent')