<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getMeta, listItems } from '../api'

const route = useRoute()
const router = useRouter()
const meta = ref({ depts: [], types: [] })
const rows = ref([])
const total = ref(0)
const loading = ref(false)
const query = reactive({
  q: route.query.q || '',
  dept: route.query.dept || '',
  type: '',
  page: 1,
  size: 10
})

async function load() {
  loading.value = true
  try {
    const d = await listItems(query)
    rows.value = d.items
    total.value = d.total
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  meta.value = await getMeta()
  await load()
})

// 筛选条件一变就重查，并把条件写进地址栏，刷新后还能复现
watch(() => [query.dept, query.type], () => { query.page = 1; load() })

function search() {
  query.page = 1
  router.replace({ query: { ...route.query, q: query.q || undefined, dept: query.dept || undefined } })
  load()
}

function open(row) {
  router.push(`/items/${encodeURIComponent(row.name)}`)
}
</script>

<template>
  <div>
    <h2 class="page-title">事项查询</h2>
    <p class="page-desc">按部门、事项类型或名称找，点进去看完整指南。</p>

    <div class="card filters">
      <el-input v-model="query.q" placeholder="按事项名称搜" clearable style="width: 260px"
                @keyup.enter="search" @clear="search" />
      <el-select v-model="query.dept" placeholder="全部部门" clearable style="width: 260px">
        <el-option v-for="d in meta.depts" :key="d.dept" :label="`${d.dept}（${d.n}）`" :value="d.dept" />
      </el-select>
      <el-select v-model="query.type" placeholder="全部类型" clearable style="width: 160px">
        <el-option v-for="t in meta.types" :key="t.type" :label="`${t.type}（${t.n}）`" :value="t.type" />
      </el-select>
      <el-button type="primary" @click="search">查询</el-button>
    </div>

    <div class="card">
      <el-table :data="rows" v-loading="loading" @row-click="open" row-class-name="row" style="width: 100%">
        <el-table-column prop="name" label="事项名称" min-width="320" />
        <el-table-column prop="dept" label="办理部门" width="240" />
        <el-table-column prop="type" label="类型" width="120" />
      </el-table>
      <el-pagination class="pager" background layout="total, prev, pager, next" :total="total"
                     :page-size="query.size" :current-page="query.page"
                     @current-change="(p) => { query.page = p; load() }" />
    </div>
  </div>
</template>

<style scoped>
.filters { display: flex; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }
.pager { margin-top: 16px; justify-content: flex-end; }
:deep(.row) { cursor: pointer; }
</style>