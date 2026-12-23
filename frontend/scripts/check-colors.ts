// 设计 token 静态检查（#42 / #63）：
// 1. 组件与 app 代码里不得写死色值（#rgb / rgb() / hsl() / oklch() 等）；
// 2. 不得使用 Tailwind 原始色板类（bg-white、text-slate-900、bg-blue-500 等）或任意色值类（bg-[#fff]）；
// 3. 内联 style（含 :style 对象写法）的颜色属性必须使用 Nuxt UI token（var(--ui-*)）或继承关键字；
// 4. 不得再引入旧版自定义变量前缀（--xa- / --el-）。
// 颜色统一走 Nuxt UI 语义 token（bg-default / text-highlighted / border-default / text-primary 等），
// 主色与中性色在 app/app.config.ts 的 ui.colors 里映射到 Tailwind 色板。
// 用法：bun run --filter frontend check:colors
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

const root = new URL('..', import.meta.url).pathname
const targets = [join(root, 'app'), join(root, 'modules'), join(root, 'nuxt.config.ts')]

const PALETTES = [
  'white',
  'black',
  'slate',
  'gray',
  'zinc',
  'neutral',
  'stone',
  'red',
  'orange',
  'amber',
  'yellow',
  'lime',
  'green',
  'emerald',
  'teal',
  'cyan',
  'sky',
  'blue',
  'indigo',
  'violet',
  'purple',
  'fuchsia',
  'pink',
  'rose',
]

const COLOR_UTILITIES = [
  'bg',
  'text',
  'border',
  'border-[xytrblse]',
  'ring',
  'ring-offset',
  'outline',
  'divide',
  'fill',
  'stroke',
  'from',
  'via',
  'to',
  'shadow',
  'inset-shadow',
  'inset-ring',
  'decoration',
  'accent',
  'caret',
  'placeholder',
]

const RAW_LITERAL_RE = /(?<![\w&])#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b/g
const FUNCTIONAL_LITERAL_RE = /(?<![\w-])(?:rgba?|hsla?|hwb|oklch|oklab)\(/g
const PALETTE_CLASS_RE = new RegExp(
  `(?<![\\w-])(?:[a-z0-9-]+:)*(?:!)?(?:${COLOR_UTILITIES.join('|')})-(?:${PALETTES.join('|')})(?:-\\d{2,3})?(?:/\\d+)?(?![\\w-])`,
  'g',
)
const ARBITRARY_COLOR_CLASS_RE = new RegExp(
  `(?<![\\w-])(?:[a-z0-9-]+:)*(?:!)?(?:${COLOR_UTILITIES.join('|')})-\\[(?:color:)?(?:#|rgba?\\(|hsla?\\(|oklch\\(|oklab\\(|hwb\\(|color\\()`,
  'g',
)
const LEGACY_VARIABLE_RE = /--(?:xa|el)-[a-z0-9-]+/g
const INLINE_STYLE_RE = /\b(?::)?style=(?:"([^"]*)"|'([^']*)')/g
// 匹配 `style="color: #fff"` 与 `:style="{ color: 'red' }"` 两种写法。
const INLINE_COLOR_PROPERTY_RE = /(?:^|[;{\s,])(['"]?)(?:background-color|backgroundColor|border-color|borderColor|color|fill|stroke)\1\s*:\s*(['"]?)([^;}'"]*)\2/g
const INLINE_COLOR_KEYWORDS = /\b(?:white|black|red|green|blue|yellow|gray|grey|orange|purple|pink|silver|navy|teal|maroon|olive|lime|aqua|fuchsia)\b/i

interface Issue {
  file: string
  line: number
  message: string
}

function collectFiles(target: string): string[] {
  if (statSync(target).isFile()) {
    return /\.(vue|ts|css)$/.test(target) ? [target] : []
  }
  const files: string[] = []
  for (const entry of readdirSync(target)) {
    const full = join(target, entry)
    if (statSync(full).isDirectory()) {
      if (entry === 'client') continue
      files.push(...collectFiles(full))
    }
    else if (/\.(vue|ts|css)$/.test(entry)) {
      files.push(full)
    }
  }
  return files.sort()
}

/** 去掉注释，避免 issue 号（#62）或文档里的示例色值误报；保留行号。 */
function stripComments(source: string): string {
  const code = source
    .replace(/<!--[\s\S]*?-->/g, match => match.replace(/[^\n]/g, ' '))
    .replace(/\/\*[\s\S]*?\*\//g, match => match.replace(/[^\n]/g, ' '))
  let result = ''
  let quote: string | null = null
  for (let index = 0; index < code.length; index += 1) {
    const char = code[index]!
    const next = code[index + 1]
    if (quote) {
      result += char
      if (char === '\\') {
        result += next ?? ''
        index += 1
      }
      else if (char === quote) {
        quote = null
      }
      continue
    }
    if (char === '"' || char === '\'' || char === '`') {
      quote = char
      result += char
      continue
    }
    if (char === '/' && next === '/') {
      const previous = result.trimEnd().at(-1)
      // 跳过 URL 里的 `//`，只去掉真正的行注释。
      if (previous !== ':') {
        while (index < code.length && code[index] !== '\n') {
          result += ' '
          index += 1
        }
        result += code[index] ?? ''
        continue
      }
    }
    result += char
  }
  return result
}

function lineNumberAt(source: string, index: number): number {
  return source.slice(0, index).split('\n').length
}

function checkSource(file: string, source: string): Issue[] {
  const issues: Issue[] = []
  const code = stripComments(source)
  const rel = relative(root, file)

  function report(regex: RegExp, message: (match: string) => string) {
    for (const match of code.matchAll(regex)) {
      issues.push({ file: rel, line: lineNumberAt(code, match.index), message: message(match[0]) })
    }
  }

  report(RAW_LITERAL_RE, match => `写死的十六进制色值 "${match}"，请改用 Nuxt UI 语义 token`)
  report(FUNCTIONAL_LITERAL_RE, match => `写死的颜色函数 "${match}..."，请改用 Nuxt UI 语义 token`)
  report(PALETTE_CLASS_RE, match => `Tailwind 原始色板类 "${match}"，请改用语义 token（bg-default / text-muted / border-default 等）`)
  report(ARBITRARY_COLOR_CLASS_RE, match => `任意色值类 "${match}..."，请改用语义 token`)
  report(LEGACY_VARIABLE_RE, match => `旧版自定义变量 "${match}"，已废弃，请改用 --ui-* / Nuxt UI 语义 token`)

  for (const styleMatch of code.matchAll(INLINE_STYLE_RE)) {
    const styleValue = styleMatch[1] ?? styleMatch[2] ?? ''
    for (const propMatch of styleValue.matchAll(INLINE_COLOR_PROPERTY_RE)) {
      const value = propMatch[3]?.trim() ?? ''
      const usesToken = /var\(--ui-/.test(value)
      const isKeyword = /^(?:inherit|currentcolor|transparent|none)$/i.test(value)
      if (!usesToken && !isKeyword && (INLINE_COLOR_KEYWORDS.test(value) || /#|\(/.test(value))) {
        issues.push({
          file: rel,
          line: lineNumberAt(code, styleMatch.index ?? 0),
          message: `内联 style 写死颜色 "${value}"，请改用 var(--ui-*) 语义 token`,
        })
      }
    }
  }

  return issues
}

const issues = targets.flatMap(collectFiles).flatMap(file => checkSource(file, readFileSync(file, 'utf8')))

if (issues.length) {
  console.error(`design token check failed (${relative(process.cwd(), root) || '.'}):`)
  for (const issue of issues) console.error(`- ${issue.file}:${issue.line}: ${issue.message}`)
  process.exit(1)
}

console.log('design token check passed: no hardcoded colors in app code')
