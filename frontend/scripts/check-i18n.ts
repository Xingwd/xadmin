// i18n 静态检查（#58 retro）：
// 1. zh-cn 与 en 的 key 集合必须一致；
// 2. 两个语言包里的每个 key 都必须在 frontend/app 源码中被引用。
// 用法：bun run --filter frontend check:i18n
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

const root = new URL('..', import.meta.url).pathname
const appDir = join(root, 'app')
const locales = ['i18n/locales/zh-cn.ts', 'i18n/locales/en.ts']

function loadLocale(path: string): Record<string, unknown> {
  const source = readFileSync(join(root, path), 'utf8')
  // 语言包只导出 defineI18nLocale(() => ({ ... }))，没有 import。
  const factory = new Function(
    'defineI18nLocale',
    source.replace(/^export default /, 'return '),
  ) as (define: (fn: () => unknown) => unknown) => unknown
  return factory(fn => fn()) as Record<string, unknown>
}

function flattenKeys(value: unknown, prefix = ''): string[] {
  if (!value || typeof value !== 'object') return prefix ? [prefix] : []
  return Object.entries(value as Record<string, unknown>).flatMap(([key, child]) =>
    flattenKeys(child, prefix ? `${prefix}.${key}` : key))
}

function collectSourceFiles(dir: string): string[] {
  const files: string[] = []
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry)
    if (statSync(full).isDirectory()) {
      if (entry === 'client') continue
      files.push(...collectSourceFiles(full))
    }
    else if (/\.(vue|ts)$/.test(entry)) {
      files.push(full)
    }
  }
  return files
}

const localeKeys = locales.map((path) => {
  const keys = new Set(flattenKeys(loadLocale(path)))
  return { path, keys }
})

const [zh, en] = localeKeys
const missingInEn = [...zh!.keys].filter(key => !en!.keys.has(key)).sort()
const missingInZh = [...en!.keys].filter(key => !zh!.keys.has(key)).sort()

const source = collectSourceFiles(appDir)
  .map(file => readFileSync(file, 'utf8'))
  .join('\n')

// 动态 key（如 t(`modules.${view}`)）视为整个前缀都已被引用。
const dynamicPrefixes = [...source.matchAll(/`([A-Za-z0-9_.]+)\.\$\{/g)]
  .map(match => `${match[1]}.`)
const isReferenced = (key: string) =>
  dynamicPrefixes.some(prefix => key.startsWith(prefix))
  || source.includes(key)

const unused = [...zh!.keys].filter(key => !isReferenced(key)).sort()

const problems: string[] = []
if (missingInEn.length) problems.push(`keys missing in en: ${missingInEn.join(', ')}`)
if (missingInZh.length) problems.push(`keys missing in zh-cn: ${missingInZh.join(', ')}`)
if (unused.length) problems.push(`unused keys: ${unused.join(', ')}`)

if (problems.length) {
  console.error(`i18n check failed (${relative(process.cwd(), root) || '.'}):`)
  for (const problem of problems) console.error(`- ${problem}`)
  process.exit(1)
}

console.log(`i18n check passed: ${zh!.keys.size} keys in sync and referenced`)
