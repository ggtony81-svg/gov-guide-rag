import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'

import App from './App.vue'
import router from './router'
import './styles/main.css'

createApp(App)
  .use(ElementPlus, { locale: zhCn })
  .use(router)
  .mount('#app')

// 演示期显示层脱敏：只改页面文本，不改数据库和接口。
// 老师要求不出现具体地名；正式部署时删掉这一段即可恢复真实地名。
const PLACE_MASK = [
  ['江苏省', '某省'], ['江苏', '某省'],
  ['苏州市', '某市'], ['苏州', '某市'],
  ['姑苏区', '某区'], ['平泷路', '某路'], ['城市生活广场', '某广场'],
  ['0512', '0XXX'],
]

function maskTextNode(node) {
  const before = node.nodeValue
  let after = before
  for (const [from, to] of PLACE_MASK) after = after.split(from).join(to)
  if (after !== before) node.nodeValue = after
}

function maskTree(root = document.body) {
  if (!root) return
  if (root.nodeType === Node.TEXT_NODE) {
    maskTextNode(root)
    return
  }
  if (root.nodeType !== Node.ELEMENT_NODE) return
  if (['SCRIPT', 'STYLE', 'TEXTAREA'].includes(root.tagName)) return
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  let node = walker.nextNode()
  while (node) {
    maskTextNode(node)
    node = walker.nextNode()
  }
}

maskTree()
new MutationObserver((mutations) => {
  for (const m of mutations) {
    if (m.type === 'characterData') maskTextNode(m.target)
    for (const node of m.addedNodes) maskTree(node)
  }
}).observe(document.body, { subtree: true, childList: true, characterData: true })