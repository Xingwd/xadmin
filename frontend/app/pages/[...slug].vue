<script setup lang="ts">
import { MENU_COMPONENTS } from '~/utils/menu-components'

const route = useRoute()
const userStore = useUserStore()
const tabsStore = useTabsStore()

const path = computed(() => normalizeMenuPath(route.path))
const menu = computed(() => findMenuByPath(userStore.menus, path.value))
const generation = computed(() =>
  menu.value ? (tabsStore.generations[menu.value.code] ?? 0) : 0,
)
const componentKey = computed(() =>
  menu.value ? `${menu.value.code}#${generation.value}` : 'missing',
)
const loader = computed(() => {
  if (menu.value?.menu_item_type !== 'tab' || !menu.value.component) return null
  return MENU_COMPONENTS[menu.value.component] ?? null
})

const asyncView = shallowRef<Component | null>(null)
watch(
  loader,
  (load) => {
    asyncView.value = load ? defineAsyncComponent(load) : null
  },
  { immediate: true },
)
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
