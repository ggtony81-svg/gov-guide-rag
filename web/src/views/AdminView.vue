<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  adminAliases, adminCreateNotice, adminDebug, adminDeleteAlias, adminHealth, adminImport,
  adminItems, adminLogs, adminMetrics, adminNotices, adminOfflineNotice, adminOnlineNotice,
  adminReindex, adminSelftest, adminUpdateItem, adminUpdateNotice, adminUpsertAlias
} from '../api'

const tab = ref('health')
const metrics = ref(null)
const health = ref(null)
const selfcheck = ref(null)
const checking = ref(false)

async function loadHealth() {
  health.value = await adminHealth()
}

async function runSelftest() {
  checking.value = true
  try {
    selfcheck.value = await adminSelftest()
    await loadHealth()          // 自检后模型已加载，刷新状态卡
  } finally {
    checking.value = false
  }
}

// ---------- 检索调试 ----------
const dq = ref('失业了能领多久失业金')
const debug = ref(null)
const debugging = ref(false)

async function runDebug() {
  if (!dq.value.trim()) return
  debugging.value = true
  try {
    debug.value = await adminDebug(dq.value.trim())
  } finally {
    debugging.value = false
  }
}

// ---------- 事项 ----------
const items = ref([])
const itemQuery = reactive({ q: '', page: 1, size: 10, total: 0 })
const itemDialog = reactive({ open: false, id: null, name: '', dept: '', type: '', url: '' })

async function loadItems() {
  const d = await adminItems({ q: itemQuery.q, page: itemQuery.page, size: itemQuery.size })
  items.value = d.items
  itemQuery.total = d.total
}

function editItem(row) {
  Object.assign(itemDialog, { open: true, ...row })
}

async function saveItem() {
  await adminUpdateItem(itemDialog.id, {
    dept: itemDialog.dept, type: itemDialog.type, url: itemDialog.url
  })
  ElMessage.success('已保存')
  itemDialog.open = false
  await loadItems()
}

// ---------- 别名 ----------
const aliases = ref([])
const aliasForm = reactive({ term: '', expansions: '' })

async function loadAliases() {
  aliases.value = (await adminAliases()).items
}

async function addAlias() {
  const words = aliasForm.expansions.split(/[,，、\s]+/).filter(Boolean)
  if (!aliasForm.term.trim() || !words.length) {
    ElMessage.warning('别名和扩展词都要填')
    return
  }
  await adminUpsertAlias(aliasForm.term.trim(), words)
  ElMessage.success('已保存，检索立即生效')
  aliasForm.term = ''
  aliasForm.expansions = ''
  await loadAliases()
}

async function removeAlias(term) {
  await ElMessageBox.confirm(`删除别名「${term}」？`, '确认', { type: 'warning' })
  await adminDeleteAlias(term)
  ElMessage.success('已删除')
  await loadAliases()
}

// ---------- 公告 ----------
const notices = ref([])
const itemOptions = ref([])
const itemLoading = ref(false)
const noticeDialog = reactive({
  open: false, id: null, title: '', body: '', category: '通知', item_name: ''
})

async function searchNoticeItems(keyword) {
  if (!keyword) return
  itemLoading.value = true
  try {
    const d = await adminItems({ q: keyword, size: 20 })
    itemOptions.value = d.items.map((i) => i.name)
  } finally {
    itemLoading.value = false
  }
}

async function loadNotices() {
  notices.value = (await adminNotices()).items
}

function newNotice() {
  Object.assign(noticeDialog, {
    open: true, id: null, title: '', body: '', category: '通知', item_name: ''
  })
}

function editNotice(row) {
  Object.assign(noticeDialog, { open: true, ...row })
}

async function saveNotice() {
  if (!noticeDialog.title.trim() || !noticeDialog.body.trim()) {
    ElMessage.warning('标题和正文都要填')
    return
  }
  const payload = {
    title: noticeDialog.title, body: noticeDialog.body,
    category: noticeDialog.category, item_name: noticeDialog.item_name
  }
  if (noticeDialog.id) await adminUpdateNotice(noticeDialog.id, payload)
  else await adminCreateNotice(payload)
  ElMessage.success('已保存')
  noticeDialog.open = false
  await loadNotices()
}

async function toggleNotice(row) {
  if (row.status === '已发布') await adminOfflineNotice(row.id)
  else await adminOnlineNotice(row.id)
  ElMessage.success('状态已更新')
  await loadNotices()
}

// ---------- 日志与维护 ----------
const logs = ref([])
const logFilter = ref('')

async function loadLogs() {
  const params = { limit: 50 }
  if (logFilter.value !== '') params.refused = Number(logFilter.value)
  logs.value = (await adminLogs(params)).items
}

async function loadMetrics() {
  metrics.value = await adminMetrics()
}

async function doReindex() {
  await ElMessageBox.confirm('按当前知识块重建向量索引，约 10 秒，期间检索变慢。继续？',
    '重建索引', { type: 'warning' })
  const info = await adminReindex()
  ElMessage.success(`索引已重建：${info.vectors} 条 / ${info.dim} 维 / ${info.elapsed_ms} ms`)
  await loadMetrics()
}

async function doImport() {
  await ElMessageBox.confirm('从 data/processed 重新导入指南并重建索引，继续？', '重新导入',
    { type: 'warning' })
  const d = await adminImport()
  ElMessage.success(`导入完成：知识块 ${d.import.total.chunks}，向量 ${d.index.vectors}`)
  await loadMetrics()
}

function switchTab(name) {
  if (name === 'items') loadItems()
  if (name === 'aliases') loadAliases()
  if (name === 'notices') loadNotices()
  if (name === 'logs') loadLogs()
}

onMounted(() => { loadMetrics(); loadHealth(); runDebug() })
</script>

<template>
  <div>
    <h2 class="page-title">管理后台</h2>
    <p class="page-desc">知识库、别名、公告都在这里维护；检索调试是答辩讲链路的那一页。</p>

    <el-row v-if="metrics" :gutter="12" class="stats">
      <el-col :span="4"><div class="card stat"><b>{{ metrics.corpus.items }}</b><span>事项</span></div></el-col>
      <el-col :span="4"><div class="card stat"><b>{{ metrics.corpus.chunks }}</b><span>知识块</span></div></el-col>
      <el-col :span="4"><div class="card stat"><b>{{ metrics.corpus.aliases }}</b><span>别名</span></div></el-col>
      <el-col :span="4"><div class="card stat"><b>{{ metrics.runtime.logs }}</b><span>问答</span></div></el-col>
      <el-col :span="4"><div class="card stat"><b>{{ (metrics.runtime.refuse_rate * 100).toFixed(0) }}%</b><span>拒答率</span></div></el-col>
      <el-col :span="4"><div class="card stat"><b>{{ metrics.offline['P@1'] }}</b><span>离线 P@1</span></div></el-col>
    </el-row>

    <el-tabs v-model="tab" @tab-change="switchTab">
      <el-tab-pane label="系统状态" name="health">
        <div v-if="health" class="card">
          <h3>后端在跑什么</h3>
          <el-row :gutter="12">
            <el-col :span="8">
              <div class="check">
                <el-tag :type="health.database.ok ? 'success' : 'danger'" effect="plain">
                  MySQL {{ health.database.ok ? '已连接' : '连接失败' }}
                </el-tag>
                <div class="muted">库 {{ health.database.name }} · {{ health.database.latency_ms }} ms
                  · 事项 {{ health.database.corpus.items }} / 块 {{ health.database.corpus.chunks }}</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="check">
                <el-tag :type="health.models.embedding.loaded ? 'success' : 'info'" effect="plain">
                  向量模型{{ health.models.embedding.loaded ? '已加载' : '待首次调用' }}
                </el-tag>
                <div class="muted">{{ health.models.embedding.name }}（本地缓存）</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="check">
                <el-tag :type="health.models.reranker.loaded ? 'success' : 'info'" effect="plain">
                  重排模型{{ health.models.reranker.loaded ? '已加载' : '待首次调用' }}
                </el-tag>
                <div class="muted">{{ health.models.reranker.name }}</div>
              </div>
            </el-col>
          </el-row>
          <el-row :gutter="12" class="mt">
            <el-col :span="8">
              <div class="check">
                <el-tag type="success" effect="plain">向量索引</el-tag>
                <div class="muted">{{ health.index.vectors.count }} 条 × {{ health.index.vectors.dim }} 维
                  · {{ health.index.vectors.file_mb }} MB（本地 npy）</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="check">
                <el-tag :type="health.llm.configured ? 'success' : 'danger'" effect="plain">
                  大模型{{ health.llm.configured ? '已配置' : '未配置' }}
                </el-tag>
                <div class="muted">{{ health.llm.model }}</div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="check">
                <el-tag effect="plain">近期延迟</el-tag>
                <div class="muted">P50 {{ health.recent.p50_ms }} ms · P95 {{ health.recent.p95_ms }} ms
                  （近 {{ health.recent.sampled }} 条）</div>
              </div>
            </el-col>
          </el-row>
          <div class="muted mt">运行环境：Python {{ health.runtime.python }} · {{ health.runtime.platform }}</div>
        </div>

        <div class="card">
          <div class="row">
            <el-button type="primary" :loading="checking" @click="runSelftest">跑一次自检</el-button>
            <span class="muted">三条固定问题走完检索与重排，不调用大模型，几秒出结果</span>
          </div>
          <el-table v-if="selfcheck" :data="selfcheck.queries" size="small">
            <el-table-column prop="query" label="问题" min-width="220" />
            <el-table-column prop="expanded" label="别名扩展后" min-width="240" show-overflow-tooltip />
            <el-table-column prop="top1" label="Top1 事项" min-width="200" show-overflow-tooltip />
            <el-table-column prop="merged" label="候选" width="70" />
            <el-table-column prop="ms" label="耗时 ms" width="90" />
            <el-table-column prop="rerank" label="重排分" width="90" />
          </el-table>
          <div v-if="selfcheck" class="muted mt">
            平均 {{ selfcheck.avg_ms }} ms · 三条都命中：{{ selfcheck.ok ? '是' : '否' }}
          </div>
        </div>
      </el-tab-pane>

      <el-tab-pane label="检索调试" name="debug">
        <div class="row">
          <el-input v-model="dq" style="max-width: 460px" placeholder="输入一个问题，看两路召回与重排"
                    @keyup.enter="runDebug" />
          <el-button type="primary" :loading="debugging" @click="runDebug">检索</el-button>
        </div>

        <template v-if="debug">
          <div class="card">
            <div class="meta">
              <span class="muted">别名扩展后：</span>
              <el-tag effect="plain">{{ debug.expanded }}</el-tag>
            </div>
            <div class="meta muted">
              参数：BM25 取 {{ debug.params.bm25_top_k }} · 向量取 {{ debug.params.vec_top_k }} ·
              事项名权重 {{ debug.params.name_weight }} · 合并后 {{ debug.merged }} 条 ·
              重排取 {{ debug.params.rerank_top_k }}
            </div>
          </div>

          <el-row :gutter="12">
            <el-col :span="12">
              <div class="card">
                <h3>BM25 前十（字面命中）</h3>
                <el-table :data="debug.bm25" size="small" max-height="320">
                  <el-table-column type="index" width="46" />
                  <el-table-column prop="item" label="事项" min-width="140" show-overflow-tooltip />
                  <el-table-column prop="kind" label="块" width="80" />
                  <el-table-column prop="score" label="分" width="80" />
                </el-table>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="card">
                <h3>向量前十（语义相近）</h3>
                <el-table :data="debug.vec" size="small" max-height="320">
                  <el-table-column type="index" width="46" />
                  <el-table-column prop="item" label="事项" min-width="140" show-overflow-tooltip />
                  <el-table-column prop="kind" label="块" width="80" />
                  <el-table-column prop="score" label="相似度" width="80" />
                </el-table>
              </div>
            </el-col>
          </el-row>

          <div class="card">
            <h3>重排之后（最终交给大模型的就是前几条）</h3>
            <el-table :data="debug.reranked" size="small">
              <el-table-column type="index" width="46" label="#" />
              <el-table-column prop="item" label="事项" min-width="220" show-overflow-tooltip />
              <el-table-column prop="kind" label="块" width="90" />
              <el-table-column prop="bm25" label="BM25" width="90" />
              <el-table-column prop="vec" label="向量" width="90" />
              <el-table-column prop="rerank" label="重排分" width="100" />
            </el-table>
          </div>
        </template>
      </el-tab-pane>

      <el-tab-pane label="事项" name="items">
        <div class="row">
          <el-input v-model="itemQuery.q" placeholder="按名称搜" style="max-width: 280px"
                    @keyup.enter="itemQuery.page = 1; loadItems()" />
          <el-button @click="itemQuery.page = 1; loadItems()">查询</el-button>
          <el-button @click="doImport">重新导入指南</el-button>
          <el-button type="warning" plain @click="doReindex">重建索引</el-button>
        </div>
        <el-table :data="items" style="width: 100%">
          <el-table-column prop="name" label="事项" min-width="260" show-overflow-tooltip />
          <el-table-column prop="dept" label="部门" min-width="200" />
          <el-table-column prop="type" label="类型" width="110" />
          <el-table-column label="操作" width="80">
            <template #default="{ row }">
              <el-button link type="primary" @click="editItem(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination class="pager" background layout="total, prev, pager, next"
                       :total="itemQuery.total" :page-size="itemQuery.size"
                       :current-page="itemQuery.page"
                       @current-change="(p) => { itemQuery.page = p; loadItems() }" />
      </el-tab-pane>

      <el-tab-pane label="别名" name="aliases">
        <div class="row">
          <el-input v-model="aliasForm.term" placeholder="口语说法，如：社保卡" style="max-width: 220px" />
          <el-input v-model="aliasForm.expansions" placeholder="官方词，多个用逗号分隔"
                    style="max-width: 380px" />
          <el-button type="primary" @click="addAlias">添加/更新</el-button>
        </div>
        <el-table :data="aliases" style="width: 100%" max-height="520">
          <el-table-column prop="term" label="口语说法" width="200" />
          <el-table-column label="扩展为" min-width="320">
            <template #default="{ row }">
              <el-tag v-for="w in row.expansions" :key="w" size="small" effect="plain" class="tag">{{ w }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="updated_at" label="更新时间" width="170" />
          <el-table-column label="操作" width="80">
            <template #default="{ row }">
              <el-button link type="danger" @click="removeAlias(row.term)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="公告" name="notices">
        <div class="row">
          <el-button type="primary" @click="newNotice">发布公告</el-button>
        </div>
        <el-table :data="notices" style="width: 100%">
          <el-table-column prop="id" label="#" width="60" />
          <el-table-column prop="title" label="标题" min-width="260" show-overflow-tooltip />
          <el-table-column prop="category" label="分类" width="90" />
          <el-table-column prop="item_name" label="关联事项" min-width="220" show-overflow-tooltip />
          <el-table-column prop="publish_time" label="发布时间" width="170" />
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag size="small" :type="row.status === '已发布' ? 'success' : 'info'" effect="plain">
                {{ row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140">
            <template #default="{ row }">
              <el-button link type="primary" @click="editNotice(row)">编辑</el-button>
              <el-button link :type="row.status === '已发布' ? 'warning' : 'success'"
                         @click="toggleNotice(row)">
                {{ row.status === '已发布' ? '下架' : '上架' }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="问答日志" name="logs">
        <div class="row">
          <el-select v-model="logFilter" style="width: 150px" @change="loadLogs">
            <el-option label="全部" value="" />
            <el-option label="已回答" value="0" />
            <el-option label="已拒答" value="1" />
          </el-select>
        </div>
        <el-table :data="logs" style="width: 100%" max-height="560">
          <el-table-column prop="id" label="#" width="60" />
          <el-table-column prop="query" label="问题" min-width="220" />
          <el-table-column prop="top_item" label="顶层事项" min-width="200" show-overflow-tooltip />
          <el-table-column label="结果" width="80">
            <template #default="{ row }">
              <el-tag size="small" :type="row.refused ? 'warning' : 'success'" effect="plain">
                {{ row.refused ? '拒答' : '答' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="refuse_reason" label="原因" min-width="200" show-overflow-tooltip />
          <el-table-column prop="latency_ms" label="ms" width="80" />
          <el-table-column prop="created_at" label="时间" width="170" />
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="itemDialog.open" title="编辑事项" width="520px">
      <el-form label-width="80px">
        <el-form-item label="事项"><el-input v-model="itemDialog.name" disabled /></el-form-item>
        <el-form-item label="部门"><el-input v-model="itemDialog.dept" /></el-form-item>
        <el-form-item label="类型"><el-input v-model="itemDialog.type" /></el-form-item>
        <el-form-item label="原文 URL"><el-input v-model="itemDialog.url" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="itemDialog.open = false">取消</el-button>
        <el-button type="primary" @click="saveItem">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="noticeDialog.open" :title="noticeDialog.id ? '编辑公告' : '发布公告'" width="620px">
      <el-form label-width="90px">
        <el-form-item label="标题"><el-input v-model="noticeDialog.title" /></el-form-item>
        <el-form-item label="分类">
          <el-select v-model="noticeDialog.category" style="width: 160px">
            <el-option v-for="c in ['通知', '指南更新', '办事提醒']" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="关联事项">
          <el-select v-model="noticeDialog.item_name" filterable remote clearable
                     :remote-method="searchNoticeItems" :loading="itemLoading"
                     placeholder="输入事项名搜索；可空，填了问答会带出这条公告"
                     style="width: 100%">
            <el-option v-for="n in itemOptions" :key="n" :label="n" :value="n" />
          </el-select>
        </el-form-item>
        <el-form-item label="正文">
          <el-input v-model="noticeDialog.body" type="textarea" :rows="6" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="noticeDialog.open = false">取消</el-button>
        <el-button type="primary" @click="saveNotice">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.stats { margin-bottom: 16px; }
.stat { display: flex; align-items: baseline; gap: 8px; }
.stat b { font-size: 22px; color: #1d4ed8; }
.stat span { color: #606266; font-size: 12px; }
.card { margin-bottom: 12px; }
.row { display: flex; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }
.meta { margin-bottom: 8px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
h3 { margin: 0 0 12px; font-size: 15px; }
.pager { margin-top: 12px; justify-content: flex-end; }
.tag { margin: 0 6px 6px 0; }
.check { padding: 4px 0; }
.check .muted { margin-top: 6px; line-height: 1.7; }
.mt { margin-top: 14px; }
</style>