<script setup>
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'

const doc = ref(null)
const q = ref('')
const error = ref('')

const ORDER = ['群众端', '登录', '导办员', '管理员', '系统']
const METHOD_COLOR = { get: '#1d4ed8', post: '#15803d', put: '#b45309', delete: '#b91c1c', patch: '#7c3aed' }

onMounted(async () => {
  try {
    const { data } = await axios.get('/openapi.json')
    doc.value = data
  } catch (e) {
    error.value = '读取 openapi.json 失败：' + (e.message || e)
  }
})

function resolve(schema) {
  if (!schema) return {}
  if (schema.$ref) {
    const name = schema.$ref.split('/').pop()
    return doc.value?.components?.schemas?.[name] || {}
  }
  return schema
}

function paramsOf(op) {
  const out = []
  ;(op.parameters || []).forEach((p) => {
    if (['x-token'].includes(String(p.name).toLowerCase())) return
    out.push({
      name: p.name,
      where: p.in === 'path' ? '路径' : '查询',
      type: p.schema?.type || '',
      required: !!p.required,
      desc: p.description || ''
    })
  })
  const body = op.requestBody?.content?.['application/json']?.schema
  if (body) {
    const schema = resolve(body)
    const required = schema.required || []
    Object.entries(schema.properties || {}).forEach(([name, v]) => {
      const prop = resolve(v)
      out.push({
        name,
        where: '请求体',
        type: prop.type || (prop.anyOf ? '任意' : ''),
        required: required.includes(name),
        desc: prop.description || ''
      })
    })
  }
  return out
}

const groups = computed(() => {
  const d = doc.value
  if (!d) return []
  const byTag = {}
  Object.entries(d.paths || {}).forEach(([path, methods]) => {
    Object.entries(methods).forEach(([method, op]) => {
      if (!['get', 'post', 'put', 'delete', 'patch'].includes(method)) return
      const tag = (op.tags && op.tags[0]) || '其他'
      const desc = op.description || ''
      const title = op.summary || desc.split('\n')[0] || ''
      const item = {
        method: method.toUpperCase(),
        path,
        title,
        desc: title && desc.startsWith(title) ? desc.slice(title.length).trim() : desc,
        params: paramsOf(op)
      }
      if (q.value.trim()) {
        const kw = q.value.trim().toLowerCase()
        const hay = (path + ' ' + title + ' ' + desc + ' ' + tag).toLowerCase()
        if (!hay.includes(kw)) return
      }
      ;(byTag[tag] = byTag[tag] || []).push(item)
    })
  })
  const tags = Object.keys(byTag).sort((a, b) => {
    const ia = ORDER.indexOf(a) === -1 ? 99 : ORDER.indexOf(a)
    const ib = ORDER.indexOf(b) === -1 ? 99 : ORDER.indexOf(b)
    return ia - ib
  })
  return tags.map((tag) => {
    const meta = (d.tags || []).find((t) => t.name === tag) || {}
    return {
      tag,
      description: meta.description || '',
      ops: byTag[tag].sort((a, b) => a.path.localeCompare(b.path) || a.method.localeCompare(b.method))
    }
  })
})

const total = computed(() => groups.value.reduce((n, g) => n + g.ops.length, 0))
</script>

<template>
  <div>
    <h2 class="page-title">接口文档</h2>
    <p class="page-desc">
      由后端 <code>openapi.json</code> 自动渲染：分组、参数、必填项都来自真实接口定义，不是手写稿。
      需要 token 的分组在调用时把登录返回的 token 放进 <code>X-Token</code> 请求头。
    </p>

    <el-alert v-if="error" type="error" :closable="false" :title="error" />

    <div v-if="doc" class="bar">
      <el-input v-model="q" placeholder="搜路径、名称或说明，如：ask / 公告 / 材料" clearable
                style="max-width: 380px" />
      <span class="muted">{{ total }} 个接口 · {{ groups.length }} 个分组</span>
    </div>

    <div v-for="g in groups" :key="g.tag" class="group">
      <h3>{{ g.tag }}<span class="muted group-desc">{{ g.description }}</span></h3>

      <div v-for="op in g.ops" :key="op.method + op.path" class="card op">
        <div class="line">
          <span class="method" :style="{ background: METHOD_COLOR[op.method.toLowerCase()] }">
            {{ op.method }}
          </span>
          <code class="path">{{ op.path }}</code>
          <span class="title">{{ op.title }}</span>
        </div>

        <div v-if="op.desc" class="desc">{{ op.desc }}</div>

        <el-table v-if="op.params.length" :data="op.params" size="small" class="params">
          <el-table-column prop="name" label="参数" width="180" />
          <el-table-column prop="where" label="位置" width="80" />
          <el-table-column prop="type" label="类型" width="90" />
          <el-table-column label="必填" width="70">
            <template #default="{ row }">
              <el-tag v-if="row.required" size="small" type="danger" effect="plain">必填</el-tag>
              <span v-else class="muted">否</span>
            </template>
          </el-table-column>
          <el-table-column prop="desc" label="说明" min-width="220" />
        </el-table>
        <div v-else class="muted small">无参数</div>
      </div>
    </div>

    <el-empty v-if="doc && !total" description="没有匹配的接口" />
  </div>
</template>

<style scoped>
.bar { display: flex; align-items: center; gap: 14px; margin-bottom: 18px; }
.group { margin-bottom: 28px; }
.group h3 { font-size: 16px; margin: 0 0 10px; }
.group-desc { font-weight: normal; margin-left: 12px; }
.op { margin-bottom: 12px; padding: 14px 16px; }
.line { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.method {
  color: #fff; font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 4px;
  min-width: 54px; text-align: center;
}
.path { font-size: 13px; color: #1f2937; background: #f3f4f6; padding: 2px 6px; border-radius: 4px; }
.title { font-size: 13px; color: #606266; }
.desc { font-size: 13px; color: #606266; margin: 8px 0 4px; line-height: 1.7; }
.params { margin-top: 8px; }
.small { font-size: 12px; margin-top: 6px; }
code { font-family: Consolas, Monaco, monospace; }
</style>