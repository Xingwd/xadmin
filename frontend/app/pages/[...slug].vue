<script setup lang="ts">
import type { Component } from 'vue'
import { MENU_COMPONENTS } from '~/utils/menu-components'

const route = useRoute()
const userStore = useUserStore()
const tabsStore = useTabsStore()

const path = computed(() => normalizeMenuPath(route.path))
const menu = computed(() => findMenuByPath(userStore.menus, path.value))
const componentKey = computed(() =>
  menu.value ? tabsStore.tabKey(menu.value.code) : 'missing',
)

// 每个逻辑组件名只包一次 defineAsyncComponent，保证 KeepAlive 看到的组件类型稳定。
const viewCache = new Map<string, Component>()
function resolveView(componentName: string): Component | null {
  const loader = MENU_COMPONENTS[componentName]
  if (!loader) return null
  let view = viewCache.get(componentName)
  if (!view) {
    view = defineAsyncComponent(loader)
    viewCache.set(componentName, view)
  }
  return view
}

const asyncView = computed<Component | null>(() => {
  if (menu.value?.menu_item_type !== 'tab' || !menu.value.component) return null
  return resolveView(menu.value.component)
})
</script>

<template>
  <div class="h-full">
    <AppNotFound v-if="!menu" />
    <LayoutIframe
      v-else-if="menu.menu_item_type === 'iframe' && menu.url"
      :url="menu.url"
    />
    <AppNotFound v-else-if="menu.menu_item_type === 'tab' && !asyncView" />
    <template v-else-if="menu.menu_item_type === 'tab'">
      <!-- #34：KeepAlive 挂在 catch-all 内部，缓存键为 `${menuCode}#${generation}`，max 兜底 8。 -->
      <KeepAlive :max="8">
        <component
          :is="asyncView"
          :key="componentKey"
        />
      </KeepAlive>
    </template>
    <AppNotFound v-else />
  </div>
</template>
