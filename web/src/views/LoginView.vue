<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { login } from '../api'
import { auth, homeOf, setSession } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const form = reactive({ username: '', password: '' })
const loading = ref(false)

async function submit() {
  if (!form.username || !form.password) {
    ElMessage.warning('请输入账号和密码')
    return
  }
  loading.value = true
  try {
    const data = await login(form.username, form.password)
    setSession(data)
    ElMessage.success(`${data.role} ${data.username} 已登录`)
    router.replace(route.query.redirect || homeOf(data.role))
  } finally {
    loading.value = false
  }
}

function fill(name) {
  form.username = name
  form.password = '123456'
}
</script>

<template>
  <div class="wrap">
    <div class="card box">
      <h2>后台登录</h2>
      <p class="muted">
        群众端不需要登录；这里只给导办员和管理员用。<br />
        登录态存在数据库里，<b>12 小时内有效</b>，后端重启不影响；退出或过期后重新登录即可。
      </p>
      <el-form @submit.prevent="submit">
        <el-form-item>
          <el-input v-model="form.username" size="large" placeholder="账号" autocomplete="username" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.password" size="large" type="password" show-password
                    placeholder="密码" autocomplete="current-password" @keyup.enter="submit" />
        </el-form-item>
        <el-button type="primary" size="large" style="width: 100%" :loading="loading" @click="submit">
          登录
        </el-button>
      </el-form>
      <div class="demo muted">
        演示账号：
        <el-link type="primary" @click="fill('agent')">agent / 导办员</el-link>
        <el-link type="primary" @click="fill('admin')">admin / 管理员</el-link>
        （密码均为 123456）
      </div>
    </div>
  </div>
</template>

<style scoped>
.wrap { display: flex; justify-content: center; padding-top: 40px; }
.box { width: 400px; }
h2 { margin: 0 0 6px; font-size: 20px; }
.demo { margin-top: 16px; font-size: 13px; display: flex; gap: 8px; align-items: center; }
</style>