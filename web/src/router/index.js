import { createRouter, createWebHistory } from 'vue-router'
import { auth, homeOf } from '../stores/auth'

const routes = [
  { path: '/', name: 'home', component: () => import('../views/HomeView.vue'), meta: { title: '首页' } },
  { path: '/items', name: 'items', component: () => import('../views/ItemsView.vue'), meta: { title: '事项查询' } },
  { path: '/items/:name', name: 'item', component: () => import('../views/ItemDetailView.vue'), meta: { title: '事项详情' } },
  { path: '/guide', name: 'guide', component: () => import('../views/GuideView.vue'), meta: { title: '智能导办' } },
  { path: '/ask', name: 'ask', component: () => import('../views/AskView.vue'), meta: { title: '指南问答' } },
  { path: '/notices', name: 'notices', component: () => import('../views/NoticesView.vue'), meta: { title: '通知公告' } },
  { path: '/notices/:id', name: 'notice', component: () => import('../views/NoticeDetailView.vue'), meta: { title: '公告详情' } },

  { path: '/login', name: 'login', component: () => import('../views/LoginView.vue'), meta: { title: '登录', public: true } },
  { path: '/apidoc', name: 'apidoc', component: () => import('../views/ApiDocView.vue'), meta: { title: '接口文档', public: true } },
  { path: '/agent', name: 'agent', component: () => import('../views/AgentView.vue'), meta: { title: '导办员工作台', roles: ['导办员', '管理员'] } },
  { path: '/admin', name: 'admin', component: () => import('../views/AdminView.vue'), meta: { title: '管理后台', roles: ['管理员'] } },

  { path: '/:pathMatch(.*)*', redirect: '/' }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 })
})

router.beforeEach((to) => {
  if (to.meta.public || !to.meta.roles) return true
  if (!auth.token) return { path: '/login', query: { redirect: to.fullPath } }
  if (!to.meta.roles.includes(auth.role)) return { path: homeOf(auth.role) }
  return true
})

router.afterEach((to) => {
  document.title = (to.meta.title ? to.meta.title + ' - ' : '') + '政务服务智能导办'
})

export default router