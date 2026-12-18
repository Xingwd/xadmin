export interface TabItem {
  code: string
  path: string
  title: string
  affix: boolean
}

export const useTabsStore = defineStore('tabs', () => {
  const tabs = ref<TabItem[]>([])
  const generations = ref<Record<string, number>>({})
  const fullscreen = ref(false)

  function bump(code: string): void {
    generations.value[code] = (generations.value[code] ?? 0) + 1
  }

  /** 刷新后的标签栏 = 固定的首页标签 + 当前页；不持久化历史。 */
  function init(home: TabItem | null, current: TabItem | null): void {
    if (tabs.value.length) return
    const initial: TabItem[] = []
    if (home) initial.push(home)
    if (current && !initial.some(tab => tab.code === current.code)) {
      initial.push(current)
    }
    tabs.value = initial
  }

  function openTab(tab: TabItem): void {
    const existing = tabs.value.find(item => item.code === tab.code)
    if (existing) {
      existing.title = tab.title
      existing.path = tab.path
      return
    }
    if (tab.affix) tabs.value.unshift(tab)
    else tabs.value.push(tab)
  }

  function removeTabs(codes: string[]): void {
    if (!codes.length) return
    for (const code of codes) bump(code)
    tabs.value = tabs.value.filter(tab => !codes.includes(tab.code))
  }

  /** 关闭标签。若关的是当前标签，返回应跳转的相邻/首页路径；否则返回 null。 */
  function closeTab(code: string, activeCode: string | null): string | null {
    const index = tabs.value.findIndex(tab => tab.code === code)
    if (index === -1) return null
    const closing = tabs.value[index]!
    if (closing.affix) return null
    const isActive = code === activeCode
    const target = isActive
      ? (tabs.value[index + 1] ?? tabs.value[index - 1] ?? tabs.value.find(tab => tab.affix))
      : undefined
    removeTabs([code])
    return isActive ? (target?.path ?? null) : null
  }

  function closeLeft(code: string, activeCode: string | null): string | null {
    const index = tabs.value.findIndex(tab => tab.code === code)
    if (index <= 0) return null
    const removable = tabs.value.slice(0, index).filter(tab => !tab.affix).map(tab => tab.code)
    if (!removable.length) return null
    const activeRemoved = activeCode !== null && removable.includes(activeCode)
    removeTabs(removable)
    return activeRemoved ? (tabs.value.find(tab => tab.code === code)?.path ?? null) : null
  }

  function closeRight(code: string, activeCode: string | null): string | null {
    const index = tabs.value.findIndex(tab => tab.code === code)
    if (index === -1) return null
    const removable = tabs.value.slice(index + 1).filter(tab => !tab.affix).map(tab => tab.code)
    if (!removable.length) return null
    const activeRemoved = activeCode !== null && removable.includes(activeCode)
    removeTabs(removable)
    return activeRemoved ? (tabs.value.find(tab => tab.code === code)?.path ?? null) : null
  }

  function closeOthers(code: string, activeCode: string | null): string | null {
    const removable = tabs.value
      .filter(tab => !tab.affix && tab.code !== code)
      .map(tab => tab.code)
    if (!removable.length) return null
    const activeRemoved = activeCode !== null && removable.includes(activeCode)
    removeTabs(removable)
    return activeRemoved ? (tabs.value.find(tab => tab.code === code)?.path ?? null) : null
  }

  function closeAll(activeCode: string | null): string | null {
    const removable = tabs.value.filter(tab => !tab.affix).map(tab => tab.code)
    if (!removable.length) return null
    const activeRemoved = activeCode !== null && removable.includes(activeCode)
    removeTabs(removable)
    const home = tabs.value.find(tab => tab.affix) ?? tabs.value[0]
    return activeRemoved ? (home?.path ?? null) : null
  }

  /** 「刷新当前」：代际 +1，重置该页缓存实例而不影响其余标签。 */
  function refresh(code: string): void {
    bump(code)
  }

  function setFullscreen(value: boolean): void {
    fullscreen.value = value
  }

  function reset(): void {
    tabs.value = []
    generations.value = {}
    fullscreen.value = false
  }

  return {
    tabs,
    generations,
    fullscreen,
    init,
    openTab,
    closeTab,
    closeLeft,
    closeRight,
    closeOthers,
    closeAll,
    refresh,
    setFullscreen,
    reset,
  }
})
