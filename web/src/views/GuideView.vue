<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { guide } from '../api'

const route = useRoute()
const router = useRouter()
const q = ref(route.query.q || '')
const loading = ref(false)
const result = ref(null)

const EXAMPLES = ['我想开个小店要办什么', '失业了能领多久失业金', '生孩子男方有津贴吗', '医保卡里的钱能取出来吗']

async function submit() {
  const query = q.value.trim()
  if (!query || loading.value) return
  loading.value = true
  result.value = null
  try {
    result.value = await guide(query)
  } finally {
    loading.value = false
  }
}

function askDetail(it) {
  router.push({ path: '/ask', query: { q: `${it.item}怎么办理，要带什么材料` } })
}

onMounted(() => { if (q.value) submit() })
</script>

<template>
  <div>
    <h2 class="page-title">智能导办</h2>
    <p class="page-desc">说清要办什么事，系统按办事指南给出最可能的 3 个事项。这一步只检索、不生成，几秒出结果。</p>

    <div class="card">
      <el-input v-model="q" type="textarea" :rows="3" maxlength="200" show-word-limit
                placeholder="例如：我想开个小店，需要办什么手续？" />
      <div class="row">
        <el-button type="primary" size="large" :loading="loading" @click="submit">找事项</el-button>
        <span class="muted">不确定叫什么的，按平时说法说就行</span>
      </div>
      <div class="examples">
        <el-tag v-for="e in EXAMPLES" :key="e" effect="plain" @click="q = e; submit()">{{ e }}</el-tag>
      </div>
    </div>

    <div v-if="loading" class="card">
      <el-progress :percentage="100" :indeterminate="true" :show-text="false" />
      <p class="muted">别名扩展 → BM25 与向量两路召回 → 合并 → CrossEncoder 重排</p>
    </div>

    <template v-if="result">
      <div class="muted hint">
        别名扩展后：{{ result.expanded }}（合并 {{ result.merged }} 条候选，重排后取前 3）
      </div>

      <el-alert v-if="result.hint" :type="result.confidence === 'low' ? 'warning' : 'info'"
                :closable="false" class="card" :title="result.hint" />

      <el-empty v-if="!result.items.length" description="换个说法再试，或转人工留言">
        <el-button type="primary" @click="router.push({ path: '/ask', query: { q } })">
          转人工提问
        </el-button>
      </el-empty>

      <div v-for="(it, i) in result.items" :key="it.item" class="card item">
        <div class="head">
          <span class="rank">{{ i + 1 }}</span>
          <div class="main">
            <div class="name">{{ it.item }}</div>
            <div class="muted">{{ it.dept }} · 命中「{{ it.matched_kind }}」· 重排分 {{ it.rerank }}</div>
          </div>
        </div>

        <div class="fields">
          <div v-if="it.fields.limit" class="field"><span>承诺时限</span>{{ it.fields.limit }}</div>
          <div v-if="it.fields.address" class="field"><span>办理地点</span>{{ it.fields.address }}</div>
          <div v-if="it.fields.hours" class="field"><span>办理时间</span>{{ it.fields.hours }}</div>
          <div v-if="it.fields.channel" class="field"><span>办理形式</span>{{ it.fields.channel }}</div>
        </div>

        <div v-if="it.materials.length" class="mats">
          <span class="muted">主要材料：</span>{{ it.materials.join('、') }}
        </div>

        <div class="actions">
          <el-button type="primary" plain @click="router.push(`/items/${encodeURIComponent(it.item)}`)">
            看完整指南
          </el-button>
          <el-button @click="askDetail(it)">就这个事项提问</el-button>
        </div>
      </div>

      <el-alert v-if="!result.items.length" type="info" :closable="false"
                title="没有匹配到事项，换个说法再试，或直接用指南问答" />
    </template>
  </div>
</template>

<style scoped>
.card { margin-bottom: 16px; }
.row { display: flex; align-items: center; gap: 14px; margin-top: 14px; }
.examples { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
.examples :deep(.el-tag) { cursor: pointer; }
.hint { margin-bottom: 12px; }
.item .head { display: flex; gap: 12px; align-items: flex-start; margin-bottom: 14px; }
.rank { width: 26px; height: 26px; border-radius: 8px; background: #1d4ed8; color: #fff;
        display: flex; align-items: center; justify-content: center; font-size: 13px; flex: none; }
.name { font-size: 16px; font-weight: 600; margin-bottom: 4px; }
.fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 8px 16px; }
.field { font-size: 13px; color: #303133; }
.field span { color: #909399; margin-right: 8px; }
.mats { margin-top: 12px; font-size: 13px; color: #606266; }
.actions { margin-top: 16px; display: flex; gap: 10px; }
</style>