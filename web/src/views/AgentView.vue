<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  agentAnswer, agentCheck, agentQuestions, agentRecords, agentSample, agentStats
} from '../api'

const tab = ref('todo')
const questions = ref([])
const stats = ref(null)
const samples = ref([])
const records = ref([])
const recordFilter = ref('')

const dialog = reactive({ open: false, id: null, query: '', answer: '', toFaq: true })
const loading = ref(false)

async function loadQuestions() {
  questions.value = (await agentQuestions()).items
}

async function loadStats() {
  stats.value = await agentStats()
}

async function loadRecords() {
  const params = { limit: 30 }
  if (recordFilter.value !== '') params.refused = Number(recordFilter.value)
  records.value = (await agentRecords(params)).items
}

async function loadSamples() {
  loading.value = true
  try {
    samples.value = (await agentSample(5)).items
  } finally {
    loading.value = false
  }
}

function openAnswer(row) {
  Object.assign(dialog, { open: true, id: row.id, query: row.query, answer: '', toFaq: true })
}

async function submitAnswer() {
  if (!dialog.answer.trim()) {
    ElMessage.warning('答复不能为空')
    return
  }
  const res = await agentAnswer({
    question_id: dialog.id, answer: dialog.answer.trim(), to_faq: dialog.toFaq
  })
  ElMessage.success(res.faq_chunk_id ? '已答复，并沉淀为常见问题' : '已答复')
  dialog.open = false
  await Promise.all([loadQuestions(), loadStats()])
}

async function mark(item, result) {
  await agentCheck(item.id, result)
  samples.value = samples.value.filter((s) => s.id !== item.id)
  ElMessage.success('已标记为「' + result + '」')
}

function switchTab(name) {
  tab.value = name
  if (name === 'stats') loadStats()
  if (name === 'records') loadRecords()
  if (name === 'samples' && !samples.value.length) loadSamples()
}

onMounted(() => { loadQuestions(); loadStats() })
</script>

<template>
  <div>
    <h2 class="page-title">导办员工作台</h2>
    <p class="page-desc">系统答不上来的问题会落到这里；答复后可以沉淀成常见问题，下次检索就能召回。</p>

    <el-tabs v-model="tab" @tab-change="switchTab">
      <el-tab-pane label="待答复" name="todo">
        <el-empty v-if="!questions.length" description="没有待答复的问题" />
        <el-table v-else :data="questions" style="width: 100%">
          <el-table-column prop="id" label="#" width="60" />
          <el-table-column prop="query" label="问题" min-width="220" />
          <el-table-column prop="guess_item" label="系统猜的事项" min-width="200" />
          <el-table-column prop="reason" label="没答上来的原因" min-width="220" />
          <el-table-column label="操作" width="100">
            <template #default="{ row }">
              <el-button type="primary" link @click="openAnswer(row)">答复</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="质量抽检" name="samples">
        <el-button type="primary" :loading="loading" @click="loadSamples">随机抽 5 条</el-button>
        <el-empty v-if="!samples.length" description="点上面的按钮抽检已答记录" />
        <div v-for="s in samples" :key="s.id" class="card sample">
          <div class="row">
            <b>{{ s.query }}</b>
            <el-tag size="small" effect="plain">{{ s.top_item }}</el-tag>
          </div>
          <div class="answer-text small">{{ s.answer }}</div>
          <div class="row">
            <span class="muted">抽检结论：</span>
            <el-button size="small" type="success" plain @click="mark(s, '对')">对</el-button>
            <el-button size="small" type="warning" plain @click="mark(s, '不全')">不全</el-button>
            <el-button size="small" type="danger" plain @click="mark(s, '错')">错</el-button>
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="咨询统计" name="stats">
        <el-row v-if="stats" :gutter="12" class="stats">
          <el-col :span="6"><div class="card stat"><b>{{ stats.total_logs }}</b><span>累计问答</span></div></el-col>
          <el-col :span="6"><div class="card stat"><b>{{ stats.today }}</b><span>今日</span></div></el-col>
          <el-col :span="6"><div class="card stat"><b>{{ (stats.refuse_rate * 100).toFixed(1) }}%</b><span>拒答率</span></div></el-col>
          <el-col :span="6"><div class="card stat"><b>{{ stats.pending_questions }}</b><span>待答复</span></div></el-col>
        </el-row>
        <div v-if="stats" class="card">
          <h3>咨询最多的事项</h3>
          <el-empty v-if="!stats.hot_items.length" description="还没有数据" :image-size="60" />
          <div v-for="(h, i) in stats.hot_items" :key="h.item" class="hot">
            <span class="rank">{{ i + 1 }}</span>{{ h.item }}
            <span class="muted">{{ h.n }} 次</span>
          </div>
        </div>
        <div v-if="stats" class="card">
          <h3>抽检结果分布</h3>
          <el-empty v-if="!stats.checked.length" description="还没有抽检记录" :image-size="60" />
          <el-tag v-for="c in stats.checked" :key="c.checked_result" class="tag" effect="plain">
            {{ c.checked_result }}：{{ c.n }}
          </el-tag>
          <span class="muted"> 平均响应 {{ stats.avg_latency_ms }} ms</span>
        </div>
      </el-tab-pane>

      <el-tab-pane label="问答记录" name="records">
        <div class="row filter">
          <el-select v-model="recordFilter" style="width: 160px" @change="loadRecords">
            <el-option label="全部" value="" />
            <el-option label="已回答" value="0" />
            <el-option label="已拒答" value="1" />
          </el-select>
        </div>
        <el-table :data="records" style="width: 100%">
          <el-table-column prop="id" label="#" width="60" />
          <el-table-column prop="query" label="问题" min-width="240" />
          <el-table-column prop="top_item" label="顶层事项" min-width="220" />
          <el-table-column label="结果" width="90">
            <template #default="{ row }">
              <el-tag size="small" :type="row.refused ? 'warning' : 'success'" effect="plain">
                {{ row.refused ? '拒答' : '已回答' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="latency_ms" label="耗时(ms)" width="100" />
          <el-table-column prop="checked_result" label="抽检" width="80" />
          <el-table-column prop="created_at" label="时间" width="170" />
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="dialog.open" title="答复问题" width="560px">
      <el-alert :title="dialog.query" type="info" :closable="false" class="q" />
      <el-input v-model="dialog.answer" type="textarea" :rows="5" placeholder="写清办理地点、材料、时限，尽量引用指南原文" />
      <el-checkbox v-model="dialog.toFaq" class="faq">同时沉淀为常见问题（写回知识库）</el-checkbox>
      <template #footer>
        <el-button @click="dialog.open = false">取消</el-button>
        <el-button type="primary" @click="submitAnswer">提交答复</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.card { margin-bottom: 12px; }
.stats { margin-bottom: 12px; }
.stat { display: flex; align-items: baseline; gap: 8px; }
.stat b { font-size: 24px; color: #1d4ed8; }
.stat span { color: #606266; font-size: 13px; }
.sample .row { display: flex; align-items: center; gap: 10px; margin: 6px 0; }
.small { font-size: 13px; color: #606266; max-height: 90px; overflow: hidden; }
h3 { margin: 0 0 12px; font-size: 15px; }
.hot { padding: 6px 0; font-size: 14px; }
.rank { display: inline-block; width: 20px; color: #1d4ed8; }
.tag { margin-right: 8px; }
.filter { margin-bottom: 12px; }
.q { margin-bottom: 12px; }
.faq { margin-top: 12px; }
</style>