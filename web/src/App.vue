<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { logout } from './api'
import http from './api/http'
import { auth, clearSession } from './stores/auth'

const route = useRoute()
const router = useRouter()
const offline = ref(false)

async function checkBackend() {
  try {
    await http.get('/health', { timeout: 5000 })
    offline.value = false
  } catch {
    offline.value = true
  }
}

async function doLogout() {
  try {
    await logout()
  } catch {
    // token 已失效也算退出成功，继续清本地状态
  }
  clearSession()
  ElMessage.success('已退出')
  router.push('/')
}

onMounted(checkBackend)
</script>

<template>
  <el-container class="layout">
    <el-header class="header">
      <div class="brand">
        <span class="logo">导办</span>
        <div>
          <div class="title">政务服务智能导办</div>
          <div class="sub">办事指南问答 · 每条答案带出处</div>
        </div>
      </div>

      <el-menu :default-active="route.path" mode="horizontal" router class="nav" :ellipsis="false">
        <el-menu-item index="/">首页</el-menu-item>
        <el-menu-item index="/items">事项查询</el-menu-item>
        <el-menu-item index="/guide">智能导办</el-menu-item>
        <el-menu-item index="/ask">指南问答</el-menu-item>
        <el-menu-item index="/notices">通知公告</el-menu-item>
        <el-menu-item v-if="auth.token" index="/agent">工作台</el-menu-item>
        <!-- 未登录也显示入口：点进去先登录，避免“找不到后台” -->
        <el-menu-item v-if="auth.role === '管理员' || !auth.token" index="/admin">管理后台</el-menu-item>
        <el-menu-item index="/apidoc">接口文档</el-menu-item>
      </el-menu>

      <div class="user">
        <template v-if="auth.token">
          <el-tag size="small" effect="plain">{{ auth.role }}</el-tag>
          <span class="name">{{ auth.username }}</span>
          <el-button link type="primary" @click="doLogout">退出</el-button>
        </template>
        <el-button v-else link type="primary" @click="router.push('/login')">后台登录</el-button>
      </div>
    </el-header>

    <el-main class="main">
      <el-alert v-if="offline" type="error" :closable="false" class="offline"
                title="后端服务未连接，页面上的数据都取不到"
                description="在工程根目录启动后端：python -m uvicorn app.main:app --port 8000，然后点右边的重试。">
        <el-button size="small" type="primary" @click="checkBackend">重试</el-button>
      </el-alert>
      <router-view />
    </el-main>

    <el-footer class="footer">
      数据来自市级公开办事指南，仅提供办事信息查询，不代办、不采集个人信息。
    </el-footer>
  </el-container>
</template>

<style scoped>
.layout { min-height: 100vh; background: #f5f7fa; }
.header {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  background: #fff; border-bottom: 1px solid #e4e7ed; padding: 0 24px; height: 64px;
}
.brand { display: flex; align-items: center; gap: 12px; flex: none; }
.logo {
  width: 40px; height: 40px; border-radius: 8px; background: #1d4ed8; color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 600; letter-spacing: 1px;
}
.title { font-size: 17px; font-weight: 600; color: #1f2937; }
.sub { font-size: 12px; color: #909399; }
.nav { border-bottom: none; flex: 1; min-width: 0; }
.user { display: flex; align-items: center; gap: 8px; flex: none; font-size: 13px; }
.name { color: #303133; }
.main { max-width: 1180px; width: 100%; margin: 0 auto; padding: 24px 16px 40px; }
.offline { margin-bottom: 16px; }
.footer { text-align: center; color: #909399; font-size: 12px; line-height: 60px; }
</style>