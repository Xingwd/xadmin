<script setup lang="ts">
import type { UserMenuTreePublic } from '~/client'
import type { TabItem } from '~/stores/tabs'
import type { NavItem } from '~/utils/menus'

const { t, locale, locales, setLocale } = useI18n()
const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const tabsStore = useTabsStore()

const collapsed = useState('sidebar-collapsed', () => false)
const mobileOpen = ref(false)

const navItems = computed<NavItem[]>(() => buildNavItems(userStore.menus))

const homeMenu = computed(() => {
  const homePath = resolveHomePath(userStore.menus)
  return findMenuByPath(userStore.menus, homePath)
})
const currentMenu = computed(() => findMenuByPath(userStore.menus, route.path))
const activeCode = computed(() => currentMenu.value?.code ?? null)

function toTab(menu: UserMenuTreePublic): TabItem {
  return {
    code: menu.code,
    path: normalizeMenuPath(menu.path ?? '/'),
    title: menu.title,
    affix: menu.code === homeMenu.value?.code,
  }
}

watch(
  [currentMenu, homeMenu],
  () => {
    const home = homeMenu.value
    const current = currentMenu.value
    tabsStore.init(
      home ? toTab(home) : null,
      current ? toTab(current) : null,
    )
    if (current) tabsStore.openTab(toTab(current))
  },
  { immediate: true },
)

watch(() => route.path, () => {
  mobileOpen.value = false
})

const userLabel = computed(() =>
  userStore.user?.full_name || userStore.user?.email || '',
)

const userMenuItems = computed(() => [
  {
    label: userStore.user?.email ?? '',
    icon: 'i-lucide-user',
    disabled: true,
  },
  { type: 'separator' as const },
  {
    label: t('common.logout'),
    icon: 'i-lucide-log-out',
    onSelect: logout,
  },
])

const localeItems = computed(() =>
  locales.value.map(item => ({
    label: typeof item === 'string' ? item : (item.name ?? item.code),
    onSelect: () => setLocale(typeof item === 'string' ? item : item.code),
  })),
)

function logout() {
  clearSession()
  void router.push('/login')
}

function onCloseTarget(target: string | null) {
  if (target) void router.push(target)
}

function tabItems(tab: TabItem) {
  const isActive = tab.code === activeCode.value
  const index = tabsStore.tabs.findIndex(item => item.code === tab.code)
  const hasLeft = tabsStore.tabs.slice(0, index).some(item => !item.affix)
  const hasRight = tabsStore.tabs.slice(index + 1).some(item => !item.affix)
  const hasOthers = tabsStore.tabs.some(item => !item.affix && item.code !== tab.code)
  const hasClosable = tabsStore.tabs.some(item => !item.affix)

  return [
    {
      label: t('shell.tabs.refresh'),
      icon: 'i-lucide-rotate-ccw',
      disabled: !isActive,
      onSelect: () => tabsStore.refresh(tab.code),
    },
    { type: 'separator' as const },
    {
      label: t('shell.tabs.close'),
      icon: 'i-lucide-x',
      disabled: tab.affix,
      onSelect: () => onCloseTarget(tabsStore.closeTab(tab.code, activeCode.value)),
    },
    {
      label: t('shell.tabs.closeLeft'),
      icon: 'i-lucide-arrow-left-to-line',
      disabled: !hasLeft,
      onSelect: () => onCloseTarget(tabsStore.closeLeft(tab.code, activeCode.value)),
    },
    {
      label: t('shell.tabs.closeRight'),
      icon: 'i-lucide-arrow-right-to-line',
      disabled: !hasRight,
      onSelect: () => onCloseTarget(tabsStore.closeRight(tab.code, activeCode.value)),
    },
    {
      label: t('shell.tabs.closeOthers'),
      icon: 'i-lucide-minus',
      disabled: !hasOthers,
      onSelect: () => onCloseTarget(tabsStore.closeOthers(tab.code, activeCode.value)),
    },
    {
      label: t('shell.tabs.closeAll'),
      icon: 'i-lucide-square',
      disabled: !hasClosable,
      onSelect: () => onCloseTarget(tabsStore.closeAll(activeCode.value)),
    },
    { type: 'separator' as const },
    {
      label: t('shell.tabs.fullscreen'),
      icon: 'i-lucide-maximize',
      onSelect: () => {
        if (!isActive) void router.push(tab.path)
        tabsStore.setFullscreen(true)
      },
    },
  ]
}

const currentTab = computed(() =>
  tabsStore.tabs.find(tab => tab.code === activeCode.value) ?? null,
)
</script>

<template>
  <div class="flex h-screen w-full overflow-hidden bg-default text-default">
    <aside
      v-if="!tabsStore.fullscreen"
      class="hidden shrink-0 flex-col border-r border-default bg-elevated/50 transition-all lg:flex"
      :class="collapsed ? 'w-16' : 'w-60'"
    >
      <div class="flex h-14 items-center gap-2 border-b border-default px-4">
        <UIcon
          name="i-lucide-shield-check"
          class="size-6 shrink-0 text-primary"
        />
        <span
          v-if="!collapsed"
          class="truncate text-base font-semibold text-highlighted"
        >{{ t('app.name') }}</span>
      </div>

      <div class="min-h-0 flex-1 overflow-y-auto py-2">
        <UNavigationMenu
          :items="navItems"
          orientation="vertical"
          :collapsed="collapsed"
          tooltip
          :aria-label="t('shell.menus')"
          class="px-2"
        />
      </div>

      <div class="border-t border-default p-2">
        <UButton
          :icon="collapsed ? 'i-lucide-panel-left-open' : 'i-lucide-panel-left-close'"
          color="neutral"
          variant="ghost"
          size="sm"
          block
          :aria-label="collapsed ? t('shell.expand') : t('shell.collapse')"
          @click="collapsed = !collapsed"
        >
          <span v-if="!collapsed">{{ t('shell.collapse') }}</span>
        </UButton>
      </div>
    </aside>

    <div class="flex min-w-0 flex-1 flex-col">
      <header
        v-if="!tabsStore.fullscreen"
        class="flex h-14 shrink-0 items-center gap-2 border-b border-default px-3"
      >
        <UButton
          icon="i-lucide-menu"
          color="neutral"
          variant="ghost"
          class="lg:hidden"
          :aria-label="t('shell.openMenus')"
          @click="mobileOpen = true"
        />

        <div class="min-w-0 flex-1 truncate text-sm font-medium text-highlighted">
          {{ currentMenu?.title ?? t('app.name') }}
        </div>

        <UDropdownMenu :items="localeItems">
          <UButton
            icon="i-lucide-globe"
            color="neutral"
            variant="ghost"
            :aria-label="locale"
            data-testid="shell-locale-switcher"
          />
        </UDropdownMenu>

        <UColorModeSelect data-testid="shell-color-mode" />

        <UDropdownMenu :items="userMenuItems">
          <UButton
            icon="i-lucide-user"
            color="neutral"
            variant="ghost"
            :aria-label="t('shell.userMenu')"
            data-testid="user-menu"
          >
            <span class="hidden max-w-40 truncate sm:inline">{{ userLabel }}</span>
          </UButton>
        </UDropdownMenu>
      </header>

      <nav
        v-if="!tabsStore.fullscreen && tabsStore.tabs.length"
        class="flex h-10 shrink-0 items-center gap-1 overflow-x-auto border-b border-default bg-elevated/30 px-2"
        :aria-label="t('shell.tabs.label')"
        data-testid="shell-tabs"
      >
        <UContextMenu
          v-for="tab in tabsStore.tabs"
          :key="tab.code"
          :items="tabItems(tab)"
        >
          <div
            class="group flex h-8 shrink-0 items-center gap-1 rounded-md px-2 text-sm transition-colors"
            :class="tab.code === activeCode
              ? 'bg-primary/10 text-primary'
              : 'text-muted hover:bg-elevated hover:text-default'"
            :data-testid="`tab-${tab.code}`"
          >
            <button
              type="button"
              class="max-w-40 truncate"
              :aria-current="tab.code === activeCode ? 'page' : undefined"
              @click="router.push(tab.path)"
            >
              {{ tab.title }}
            </button>
            <UButton
              v-if="!tab.affix"
              icon="i-lucide-x"
              color="neutral"
              variant="ghost"
              size="xs"
              :aria-label="`${t('shell.tabs.close')} ${tab.title}`"
              @click.stop="onCloseTarget(tabsStore.closeTab(tab.code, activeCode))"
            />
          </div>
        </UContextMenu>

        <UDropdownMenu
          :items="currentTab ? tabItems(currentTab) : []"
          :disabled="!currentTab"
          class="ml-auto shrink-0"
        >
          <UButton
            icon="i-lucide-ellipsis"
            color="neutral"
            variant="ghost"
            size="sm"
            :aria-label="t('shell.tabs.actions')"
            data-testid="tabs-actions"
          />
        </UDropdownMenu>
      </nav>

      <main class="min-h-0 flex-1 overflow-auto">
        <slot />
      </main>
    </div>

    <UButton
      v-if="tabsStore.fullscreen"
      icon="i-lucide-minimize"
      color="neutral"
      variant="solid"
      class="fixed top-2 right-2 z-50"
      :aria-label="t('shell.tabs.exitFullscreen')"
      data-testid="exit-fullscreen"
      @click="tabsStore.setFullscreen(false)"
    />

    <USlideover
      v-model:open="mobileOpen"
      :title="t('shell.menus')"
      side="left"
    >
      <template #body>
        <UNavigationMenu
          :items="navItems"
          orientation="vertical"
          :aria-label="t('shell.menus')"
        />
      </template>
    </USlideover>
  </div>
</template>
