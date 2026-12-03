<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getMeta, listNotices } from '../api'

const router = useRouter()
const q = ref('')
const meta = ref({ counts: {}, depts: [], types: [] })
const notices = ref([])

onMounted(async () => {
  const [m, n] = await Promise.all([getMeta(), listNotices({ limit: 5 })])
  meta.value = m
  notices.value = n.items
})

function goAsk() {
  router.push({ path: '/ask', query: q.value ? { q: q.value } : {} })
}
</script>

<template>
  <div>
    <section class="hero">
      <h1>用日常说法，问清要办什么事</h1>
      <p>系统从办事指南里找原文，只依据原文回答，每条都标出处；指南里没有的，直接告诉你去哪问。</p>
      <div class="search">
        <el-input v-model="q" size="large" placeholder="例如：医保卡里的钱能取出来吗" clearable
                  @keyup.enter="goAsk" />
        <el-button type="primary" size="large" @click="goAsk">问一问</el-button>
      </div>
      <div class="examples">
        <span class="muted">试试：</span>
        <el-tag v-for="e in ['失业了能领多久失业金', '买新房提取公积金要带什么材料', '生孩子能领生育津贴吗']"
                :key="e" class="example" effect="plain" @click="q = e; goAsk()">{{ e }}</el-tag>
      </div>
    </section>

    <el-row :gutter="16" class="stats">
      <el-col :span="8"><div class="card stat"><b>{{ meta.counts.items || 0 }}</b><span>个事项</span></div></el-col>
      <el-col :span="8"><div class="card stat"><b>{{ meta.counts.chunks || 0 }}</b><span>个知识块</span></div></el-col>
      <el-col :span="8"><div class="card stat"><b>{{ meta.counts.aliases || 0 }}</b><span>条口语别名</span></div></el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :span="14">
        <div class="card">
          <h3>按部门找事项</h3>
          <div class="depts">
            <el-tag v-for="d in meta.depts" :key="d.dept" class="dept" effect="plain"
                    @click="router.push({ path: '/items', query: { dept: d.dept } })">
              {{ d.dept }}（{{ d.n }}）
            </el-tag>
          </div>
        </div>
      </el-col>
      <el-col :span="10">
        <div class="card">
          <h3>最新公告</h3>
          <el-empty v-if="!notices.length" description="暂无公告" :image-size="60" />
          <ul class="notice-list">
            <li v-for="n in notices" :key="n.id" @click="router.push(`/notices/${n.id}`)">
              <span class="dot" />{{ n.title }}
              <div class="muted">{{ n.publish_time }}</div>
            </li>
          </ul>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.hero { background: linear-gradient(135deg, #1d4ed8, #3b82f6); color: #fff; border-radius: 14px; padding: 36px 32px; }
.hero h1 { margin: 0 0 8px; font-size: 26px; }
.hero p { margin: 0 0 20px; opacity: .9; font-size: 14px; }
.search { display: flex; gap: 10px; max-width: 720px; }
.search :deep(.el-input__wrapper) { border-radius: 8px; }
.examples { margin-top: 14px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.examples :deep(.el-tag) { cursor: pointer; }
.stats { margin: 16px 0; }
.stat { display: flex; align-items: baseline; gap: 8px; }
.stat b { font-size: 26px; color: #1d4ed8; }
.stat span { color: #606266; font-size: 13px; }
h3 { margin: 0 0 14px; font-size: 15px; }
.depts { display: flex; flex-wrap: wrap; gap: 8px; }
.dept { cursor: pointer; }
.notice-list { list-style: none; padding: 0; margin: 0; }
.notice-list li { padding: 8px 0; cursor: pointer; font-size: 14px; border-bottom: 1px dashed #ebeef5; }
.notice-list li:last-child { border-bottom: none; }
.dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: #1d4ed8; margin-right: 8px; vertical-align: middle; }
</style>