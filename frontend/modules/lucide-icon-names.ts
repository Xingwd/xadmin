import { addTemplate, defineNuxtModule } from '@nuxt/kit'
import lucideIcons from '@iconify-json/lucide/icons.json'

// 菜单图标候选：构建期从本地 lucide 集合生成纯名称列表模板，
// 避免把整包 icons.json（含 SVG body）再打进前端 chunk（#40）。
export default defineNuxtModule({
  meta: { name: 'lucide-icon-names' },
  setup() {
    // 包含正式图标与别名：nuxt.config.ts 打包的集合两者都带。
    const names = [
      ...Object.keys(lucideIcons.icons),
      ...Object.keys(lucideIcons.aliases ?? {}),
    ].map(name => `i-lucide-${name}`)
    addTemplate({
      filename: 'lucide-icon-names.ts',
      write: true,
      getContents: () => `export const LUCIDE_ICON_NAMES: readonly string[] = ${JSON.stringify(names)}\n`,
    })
  },
})
