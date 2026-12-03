<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getNotice } from '../api'

const route = useRoute()
const router = useRouter()
const data = ref(null)
const loading = ref(true)

onMounted(async () => {
  try {
    data.value = await getNotice(route.params.id)
  } finally {
    loading.value = false
  }
})

const fmt = (t) => (t ? new Date(t).toLocaleString('zh-CN', { hour12: false }) : '')
</script>

<template>
  <div v-loading="loading">
    <el-page-header content="公告详情" @back="router.back()" class="back" />
    <div v-if="data" class="card">
      <h2>{{ data.title }}</h2>
      <div class="muted">{{ data.publisher }} · {{ fmt(data.publish_time) }}</div>
      <el-divider />
      <div class="answer-text">{{ data.body }}</div>
      <div v-if="data.item_name" class="rel">
        关联事项：
        <a href="javascript:;" @click="router.push(`/items/${encodeURIComponent(data.item_name)}`)">
          {{ data.item_name }}
        </a>
      </div>
    </div>
  </div>
</template>

<style scoped>
.back { margin-bottom: 16px; }
h2 { margin: 0 0 8px; font-size: 20px; }
.rel { margin-top: 20px; font-size: 14px; }
</style>