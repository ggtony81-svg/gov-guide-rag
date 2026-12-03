<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { checkMaterials, exportMaterialsUrl, getItem, getMaterials } from '../api'

const route = useRoute()
const router = useRouter()
const data = ref(null)
const loading = ref(true)
const active = ref('概览')

const mats = ref(null)
const owned = ref([])
const checkResult = ref(null)

const KIND_ORDER = ['概览', '受理条件', '申请材料', '办理流程', '设定依据']
const tabs = computed(() =>
  (data.value?.chunks || [])
    .filter((c) => KIND_ORDER.includes(c.kind))
    .sort((a, b) => KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind))
)

const exportHref = computed(() =>
  exportMaterialsUrl(route.params.name, owned.value)
)

onMounted(async () => {
  try {
    data.value = await getItem(route.params.name)
    if (tabs.value.length) active.value = tabs.value[0].kind
    // 材料清单提前拉好，切到「申请材料」时立刻能勾选，不用等
    if (tabs.value.some((t) => t.kind === '申请材料')) await ensureMaterials()
  } finally {
    loading.value = false
  }
})

async function ensureMaterials() {
  if (mats.value) return
  mats.value = await getMaterials(route.params.name)
}

async function doCheck() {
  checkResult.value = await checkMaterials(route.params.name, owned.value)
}

function ask() {
  router.push({ path: '/ask', query: { q: `${route.params.name}怎么办理，要带什么材料` } })
}

function fmt(t) {
  return t ? new Date(t).toLocaleString('zh-CN', { hour12: false }) : ''
}
</script>

<template>
  <div v-loading="loading">
    <el-page-header content="事项详情" @back="router.back()" class="back" />

    <template v-if="data">
      <div class="card head">
        <h2>{{ data.item.name }}</h2>
        <div class="tags">
          <el-tag effect="plain">{{ data.item.dept }}</el-tag>
          <el-tag effect="plain" type="info">{{ data.item.type }}</el-tag>
          <el-tag effect="plain" type="warning">指南抓取于 {{ data.item.fetch_date }}</el-tag>
        </div>
        <div class="actions">
          <el-button type="primary" @click="ask">就这个事项提问</el-button>
          <el-button v-if="data.item.url" tag="a" :href="data.item.url" target="_blank">看指南原文</el-button>
        </div>
      </div>

      <div class="card">
        <el-tabs v-model="active" @tab-change="(k) => k === '申请材料' && ensureMaterials()">
          <el-tab-pane v-for="t in tabs" :key="t.kind" :label="t.kind" :name="t.kind">
            <!-- 申请材料：做成可勾选的清单，能算缺件、能导出 -->
            <template v-if="t.kind === '申请材料' && mats && mats.count">
              <p class="muted">
                勾选你手上已有的材料，系统算缺件。政府核发的材料一般可现场调取，不用自己准备。
              </p>
              <el-checkbox-group v-model="owned" class="mats">
                <el-checkbox v-for="m in mats.materials" :key="m.no" :value="m.name" class="mat">
                  {{ m.no }}. {{ m.name }}
                  <span class="muted">（{{ m.source || '自备' }}，{{ m.copies }} 份）</span>
                  <el-tag v-if="!m.required" size="small" type="info" effect="plain">非必要</el-tag>
                </el-checkbox>
              </el-checkbox-group>
              <div class="actions">
                <el-button type="primary" @click="doCheck">核对缺件</el-button>
                <el-button tag="a" :href="exportHref" download>导出清单（.txt）</el-button>
              </div>
              <el-alert v-if="checkResult" class="result" type="warning" :closable="false"
                        title="核对结果">
                <pre class="pre">{{ checkResult.text }}</pre>
              </el-alert>
            </template>
            <div v-else class="answer-text">{{ t.text }}</div>
          </el-tab-pane>
        </el-tabs>
      </div>

      <div v-if="data.notices.length" class="card">
        <h3>相关公告</h3>
        <div v-for="n in data.notices" :key="n.id" class="notice" @click="router.push(`/notices/${n.id}`)">
          {{ n.title }} <span class="muted">{{ fmt(n.publish_time) }}</span>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.back { margin-bottom: 16px; }
.head h2 { margin: 0 0 12px; font-size: 20px; }
.tags { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
.actions { display: flex; gap: 10px; margin-top: 12px; }
.card { margin-bottom: 16px; }
h3 { margin: 0 0 12px; font-size: 15px; }
.notice { padding: 8px 0; border-bottom: 1px dashed #ebeef5; cursor: pointer; }
.notice:last-child { border-bottom: none; }
.mats { display: flex; flex-direction: column; gap: 6px; margin: 12px 0; }
.mat { height: auto; margin-right: 0; }
.result { margin-top: 16px; }
.pre { margin: 8px 0 0; white-space: pre-wrap; font-family: inherit; line-height: 1.8; }
</style>