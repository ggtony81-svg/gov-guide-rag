<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listNotices } from '../api'

const router = useRouter()
const items = ref([])
const loading = ref(true)

onMounted(async () => {
  try {
    items.value = (await listNotices({ limit: 50 })).items
  } finally {
    loading.value = false
  }
})

const fmt = (t) => (t ? new Date(t).toLocaleDateString('zh-CN') : '')
</script>

<template>
  <div v-loading="loading">
    <h2 class="page-title">通知公告</h2>
    <p class="page-desc">事项材料、时限有调整时在这里发布；问答命中相关事项会一并带出。</p>

    <el-empty v-if="!loading && !items.length" description="暂无公告" />
    <div v-for="n in items" :key="n.id" class="card notice" @click="router.push(`/notices/${n.id}`)">
      <div class="row">
        <el-tag size="small" effect="plain">{{ n.category }}</el-tag>
        <span class="title">{{ n.title }}</span>
      </div>
      <div class="muted">
        {{ n.publisher }} · {{ fmt(n.publish_time) }}
        <template v-if="n.item_name"> · 关联事项：{{ n.item_name }}</template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.notice { margin-bottom: 12px; cursor: pointer; }
.notice:hover { border-color: #1d4ed8; }
.row { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }
.title { font-size: 15px; font-weight: 500; }
</style>