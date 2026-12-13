<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ask } from '../api'

const route = useRoute()
const q = ref(route.query.q || '')
const loading = ref(false)
const result = ref(null)
const history = ref([])

const STORE = 'gov_ask_state'

function save() {
  // 刷新页面不丢结果：演示时手滑按 F5 不用重问
  try {
    sessionStorage.setItem(STORE, JSON.stringify({
      q: q.value, result: result.value, history: history.value
    }))
  } catch { /* 超出配额就算了 */ }
}

function restore() {
  try {
    const s = JSON.parse(sessionStorage.getItem(STORE) || '{}')
    if (s.q) q.value = s.q
    if (s.result) result.value = s.result
    if (s.history) history.value = s.history
  } catch { /* 忽略损坏的缓存 */ }
}

function clearState() {
  sessionStorage.removeItem(STORE)
  q.value = ''
  result.value = null
  history.value = []
}

const EXAMPLES = ['医保卡里的钱能取出来吗', '护照怎么办', '生孩子能领生育津贴吗', '公司不给交社保怎么办']

async function submit() {
  const query = q.value.trim()
  if (!query || loading.value) return
  loading.value = true
  result.value = null
  try {
    const d = await ask(query)
    result.value = d
    history.value.unshift({ query, refused: d.refused, at: new Date().toLocaleTimeString('zh-CN') })
    history.value = history.value.slice(0, 8)
    save()
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  if (!route.query.q) restore()
  if (q.value && !result.value) submit()
})
</script>

<template>
  <div>
    <h2 class="page-title">智能导办</h2>
    <p class="page-desc">
      先召回指南原文，再由大模型只依据原文作答；每条事实标 [编号]，点编号可看原文。
    </p>

    <div class="card">
      <el-input v-model="q" type="textarea" :rows="3" maxlength="200" show-word-limit
                placeholder="用平时说话的方式描述要办的事，例如：我失业了，能领多久失业金？" />
      <div class="row">
        <el-button type="primary" size="large" :loading="loading" @click="submit">开始导办</el-button>
        <span class="muted">单次约 5–15 秒（要跑两次大模型：判定 + 生成）</span>
      </div>
      <div class="examples">
        <el-tag v-for="e in EXAMPLES" :key="e" effect="plain" @click="q = e; submit()">{{ e }}</el-tag>
      </div>
    </div>

    <div v-if="loading" class="card">
      <el-progress :percentage="100" :indeterminate="true" :show-text="false" />
      <div class="steps">
        <p>① 别名扩展 → BM25 与向量两路召回</p>
        <p>② CrossEncoder 重排</p>
        <p>③ 大模型判定候选事项能否回答</p>
        <p>④ 按事项聚合证据 → 生成带引用的答案</p>
      </div>
    </div>

    <template v-if="result">
      <el-alert v-if="result.refused" type="warning" :closable="false" class="block"
                title="这个问题现有指南答不了，已转人工" :description="result.refuse_reason" />
      <div v-else class="card block">
        <div class="answer-head">
          <el-tag type="success" effect="plain">依据指南回答</el-tag>
          <span class="muted">耗时 {{ (result.latency_ms / 1000).toFixed(1) }} 秒</span>
        </div>
        <div class="answer-text">{{ result.answer }}</div>

        <div v-if="result.citations.length" class="citations">
          <div class="muted">引用出处：</div>
          <div v-for="c in result.citations" :key="c.n" class="cite">
            [{{ c.n }}] {{ c.item }} · {{ c.kind }}
            <a v-if="c.url" :href="c.url" target="_blank">原文</a>
          </div>
        </div>
      </div>

      <div v-if="!result.refused && result.top_items.length" class="card block">
        <h3>候选事项（重排后）</h3>
        <div class="tops">
          <div v-for="(t, i) in result.top_items" :key="t.item" class="top">
            <span class="rank">{{ i + 1 }}</span>
            <div>
              <div class="name">{{ t.item }}</div>
              <div class="muted">{{ t.dept }} · 命中「{{ t.kind }}」· 重排分 {{ t.rerank }}</div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="result.notice" class="card block">
        <h3>关联公告</h3>
        <div>{{ result.notice.title }}</div>
        <div class="muted">{{ result.notice.body }}</div>
      </div>

      <div v-if="result.evidence.length" class="card block">
        <el-collapse>
          <el-collapse-item :title="`证据原文（${result.evidence.length} 块，回答只依据这些）`">
            <div v-for="e in result.evidence" :key="e.n" class="ev">
              <div class="muted">[{{ e.n }}] {{ e.item }} · {{ e.kind }}</div>
              <div class="ev-text">{{ e.text }}</div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>
    </template>

    <div v-if="history.length" class="card">
      <div class="hist-head">
        <h3>本次会话问过</h3>
        <el-button link type="info" size="small" @click="clearState">清空</el-button>
      </div>
      <div v-for="(h, i) in history" :key="i" class="hist">
        <span class="muted">{{ h.at }}</span>
        {{ h.query }}
        <el-tag v-if="h.refused" size="small" type="warning" effect="plain">已转人工</el-tag>
      </div>
    </div>
  </div>
</template>

<style scoped>
.card { margin-bottom: 16px; }
.row { display: flex; align-items: center; gap: 14px; margin-top: 14px; }
.examples { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; }
.examples :deep(.el-tag) { cursor: pointer; }
.steps p { margin: 6px 0; color: #606266; font-size: 13px; }
.block { margin-bottom: 16px; }
.answer-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.citations { margin-top: 16px; border-top: 1px dashed #ebeef5; padding-top: 12px; }
.cite { font-size: 13px; color: #606266; margin-top: 6px; }
h3 { margin: 0 0 12px; font-size: 15px; }
.tops { display: flex; flex-direction: column; gap: 10px; }
.top { display: flex; gap: 12px; align-items: flex-start; }
.rank { width: 22px; height: 22px; border-radius: 50%; background: #eef2ff; color: #1d4ed8;
        display: flex; align-items: center; justify-content: center; font-size: 12px; flex: none; }
.name { font-size: 14px; }
.ev { margin-bottom: 12px; }
.ev-text { font-size: 13px; color: #303133; line-height: 1.8; margin-top: 4px; }
.hist { padding: 6px 0; font-size: 14px; border-bottom: 1px dashed #ebeef5; }
.hist-head { display: flex; align-items: center; justify-content: space-between; }
.hist-head h3 { margin: 0 0 12px; }
.hist:last-child { border-bottom: none; }
</style>