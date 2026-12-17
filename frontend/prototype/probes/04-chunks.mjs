// 原型验证：分析 .output/public/_nuxt 里的 chunk，回答「页面是否真被 code-split、首包是否含页面代码」。
// 只读产物，不改仓库。
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const DIR = process.argv[2] ?? '.output/public/_nuxt'
const files = readdirSync(DIR).filter(f => f.endsWith('.js'))

const MARKERS = {
  'UserView（用户管理）': '这个组件位于',
  'RoleView（角色管理）': 'system.roles',
  'A catch-all 页面': '404：菜单里没有这个路径',
  'B 外壳页': '运行时 addRoute',
  'Lab 控制台': 'PROTOTYPE · 菜单 → 路由',
}

const indexHtml = (() => {
  try {
    return readFileSync(join(DIR, '..', 'index.html'), 'utf8')
  } catch {
    return ''
  }
})()

// 首包 = 入口 + 入口直接 import 的静态依赖（递归一层）
const entryMatch = indexHtml.match(/src="\/_nuxt\/([^"]+\.js)"/)
const entry = entryMatch?.[1]

function importsOf(file) {
  const src = readFileSync(join(DIR, file), 'utf8')
  const out = new Set()
  for (const m of src.matchAll(/(?:from\s*|import\()\s*["']\.\/([^"']+\.js)["']/g)) out.add(m[1])
  for (const m of src.matchAll(/(?:from\s*|import\()\s*["']\/_nuxt\/([^"']+\.js)["']/g)) out.add(m[1])
  return [...out]
}

const firstLoad = new Set()
if (entry) {
  firstLoad.add(entry)
  for (const dep of importsOf(entry)) {
    if (files.includes(dep)) {
      firstLoad.add(dep)
      // 一层静态依赖（CSS/公共 chunk 通常在这里）
    }
  }
}

console.log(`产物目录：${DIR}`)
console.log(`JS 文件数：${files.length}`)
console.log(`index.html 入口：${entry ?? '(未找到)'}`)
console.log(`首包（入口 + 直接静态依赖）：${[...firstLoad].join(', ') || '(无)'}\n`)

for (const [label, marker] of Object.entries(MARKERS)) {
  const hits = files.filter(f => readFileSync(join(DIR, f), 'utf8').includes(marker))
  const inFirstLoad = hits.filter(f => firstLoad.has(f))
  const verdict = hits.length === 0
    ? '❌ 产物里找不到（可能被压缩掉）'
    : inFirstLoad.length > 0
      ? `⚠ 进入首包：${inFirstLoad.join(', ')}`
      : `✅ 独立 chunk：${hits.join(', ')}`
  console.log(`${label.padEnd(22)} ${verdict}`)
}

console.log('\n--- 与两条路相关的静态依赖 ---')
if (entry) {
  const src = readFileSync(join(DIR, entry), 'utf8')
  const hits = [...src.matchAll(/["']\.\/([^"']+\.js)["']/g)].map(m => m[1])
  console.log([...new Set(hits)].join(', '))
}
