import { LUCIDE_ICON_NAMES } from '#build/lucide-icon-names'

export interface IconOption {
  value: string
  label: string
  icon: string
}

// 菜单图标候选：直接取本地打包的 lucide 集合里的 `i-lucide-*` 名称，不做运行时映射（#40）。
export const LUCIDE_ICON_OPTIONS: IconOption[] = LUCIDE_ICON_NAMES.map(name => ({
  value: name,
  label: name,
  icon: name,
}))
