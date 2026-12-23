// i18n 静态检查（#58 retro / #62）：
// 1. zh-cn 与 en 的 key 集合与嵌套结构必须一致；
// 2. 两个语言包里的每个 key 都必须在 frontend/app 源码中被引用；
// 3. 同一对象内不得有重复 key（合成单文件时扁平化会静默互相覆盖）；
// 4. 文案里的尖括号占位符必须用 literal interpolation 转义（{'<'} / {'>'}），
//    否则严格消息检查会在运行期告警甚至构建失败；
// 5. 语言包目录必须每语言恰好一个整包文件（不按路由/命名空间拆分子目录）；
// 6. 不得使用带点号的字面量 key（会与嵌套对象拍平后撞路径）。
// 用法：bun run --filter frontend check:i18n
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { basename, join, relative } from 'node:path'
import ts from 'typescript'

const root = new URL('..', import.meta.url).pathname
const appDir = join(root, 'app')
const locales = ['i18n/locales/zh-cn.ts', 'i18n/locales/en.ts']
const localeDir = join(root, 'i18n/locales')

// 与 @intlify/message-compiler 的 detectHtmlTag 同源规则。
const HTML_TAG_RE = /<\/?[\w\s="/.':;#-]+>/

interface LocaleSourceIssue {
  kind: 'duplicate' | 'html'
  path: string
}

function loadLocale(path: string): Record<string, unknown> {
  const source = readFileSync(join(root, path), 'utf8')
  // 语言包只导出 defineI18nLocale(() => ({ ... }))，没有 import。
  const factory = new Function(
    'defineI18nLocale',
    source.replace(/^export default /, 'return '),
  ) as (define: (fn: () => unknown) => unknown) => unknown
  return factory(fn => fn()) as Record<string, unknown>
}

function objectPropertyName(name: ts.PropertyName): string | null {
  if (ts.isIdentifier(name) || ts.isStringLiteral(name) || ts.isNumericLiteral(name)) {
    return name.text
  }
  return null
}

function inspectLocaleSource(path: string, source: string): LocaleSourceIssue[] {
  const issues: LocaleSourceIssue[] = []
  const sourceFile = ts.createSourceFile(path, source, ts.ScriptTarget.Latest, true)

  function visit(node: ts.Node, keys: string[]) {
    if (ts.isObjectLiteralExpression(node)) {
      const seen = new Set<string>()
      for (const property of node.properties) {
        if (!ts.isPropertyAssignment(property) && !ts.isShorthandPropertyAssignment(property)) continue
        const key = objectPropertyName(property.name)
        if (key === null) continue
        if (seen.has(key)) {
          issues.push({ kind: 'duplicate', path: [...keys, key].join('.') })
        }
        else {
          seen.add(key)
        }
        if (ts.isPropertyAssignment(property)) {
          const initializer = property.initializer
          const text = ts.isStringLiteral(initializer) || ts.isNoSubstitutionTemplateLiteral(initializer)
            ? initializer.text
            : null
          if (text !== null && HTML_TAG_RE.test(text)) {
            issues.push({ kind: 'html', path: [...keys, key].join('.') })
          }
          visit(initializer, [...keys, key])
        }
      }
      return
    }
    node.forEachChild(child => visit(child, keys))
  }

  visit(sourceFile, [])
  return issues
}

function flattenKeys(value: unknown, prefix = ''): string[] {
  if (!value || typeof value !== 'object') return prefix ? [prefix] : []
  return Object.entries(value as Record<string, unknown>).flatMap(([key, child]) =>
    flattenKeys(child, prefix ? `${prefix}.${key}` : key))
}

// 递归列出语言包目录下的所有语言文件；子目录意味着按路由/命名空间拆分，不是每语言整包。
function collectLocaleFiles(dir: string, base = ''): string[] {
  const files: string[] = []
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry)
    if (statSync(full).isDirectory()) {
      files.push(...collectLocaleFiles(full, `${base}${entry}/`))
    }
    else if (/\.(ts|json|json5|ya?ml)$/.test(entry)) {
      files.push(`${base}${entry}`)
    }
  }
  return files.sort()
}

// 点号字面量 key 与嵌套对象拍平后可能撞路径（a: { b } vs 'a.b'），两种形态都算冲突。
function dottedKeyIssues(value: unknown, prefix = ''): string[] {
  if (!value || typeof value !== 'object') return []
  const issues: string[] = []
  for (const [key, child] of Object.entries(value as Record<string, unknown>)) {
    const path = prefix ? `${prefix}.${key}` : key
    if (key.includes('.')) issues.push(path)
    issues.push(...dottedKeyIssues(child, path))
  }
  return issues
}

// 中英文必须保持相同的嵌套结构（不只是拍平后的 key 集合相同）。
function structureSignature(value: unknown): string {
  if (!value || typeof value !== 'object') return 'leaf'
  return `{${Object.entries(value as Record<string, unknown>)
    .map(([key, child]) => `${JSON.stringify(key)}:${structureSignature(child)}`)
    .sort()
    .join(',')}}`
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

const localeMessages = locales.map(path => loadLocale(path))
const localeKeys = locales.map((path, index) => {
  const source = readFileSync(join(root, path), 'utf8')
  return {
    path,
    keys: new Set(flattenKeys(localeMessages[index])),
    issues: inspectLocaleSource(path, source),
    dottedKeys: dottedKeyIssues(localeMessages[index]),
    structure: structureSignature(localeMessages[index]),
  }
})

const [zh, en] = localeKeys
const missingInEn = [...zh!.keys].filter(key => !en!.keys.has(key)).sort()
const missingInZh = [...en!.keys].filter(key => !zh!.keys.has(key)).sort()
const structureMismatch = zh!.structure !== en!.structure

const duplicateKeys = localeKeys.flatMap(({ path, issues }) =>
  issues.filter(issue => issue.kind === 'duplicate').map(issue => `${path}: ${issue.path}`))
const dottedKeyPaths = localeKeys.flatMap(({ path, dottedKeys }) =>
  dottedKeys.map(key => `${path}: ${key}`))
const htmlMessages = localeKeys.flatMap(({ path, issues }) =>
  issues.filter(issue => issue.kind === 'html').map(issue => `${path}: ${issue.path}`))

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
const presentLocaleFiles = collectLocaleFiles(localeDir)
const expectedLocaleFiles = locales.map(path => basename(path)).sort()
if (presentLocaleFiles.join(',') !== expectedLocaleFiles.join(',')) {
  problems.push(`locale files must be one whole package per language (expected ${expectedLocaleFiles.join(', ')}, found ${presentLocaleFiles.join(', ') || 'none'})`)
}
if (structureMismatch) problems.push('zh-cn and en must share the same nested structure')
if (missingInEn.length) problems.push(`keys missing in en: ${missingInEn.join(', ')}`)
if (missingInZh.length) problems.push(`keys missing in zh-cn: ${missingInZh.join(', ')}`)
if (dottedKeyPaths.length) problems.push(`dotted literal keys (keep nested objects instead): ${dottedKeyPaths.join(', ')}`)
if (duplicateKeys.length) problems.push(`duplicate keys: ${duplicateKeys.join(', ')}`)
if (htmlMessages.length) {
  problems.push(`unescaped HTML-like messages (use {'<'} / {'>'}): ${htmlMessages.join(', ')}`)
}
if (unused.length) problems.push(`unused keys: ${unused.join(', ')}`)

if (problems.length) {
  console.error(`i18n check failed (${relative(process.cwd(), root) || '.'}):`)
  for (const problem of problems) console.error(`- ${problem}`)
  process.exit(1)
}

console.log(`i18n check passed: ${zh!.keys.size} keys in sync and referenced`)
