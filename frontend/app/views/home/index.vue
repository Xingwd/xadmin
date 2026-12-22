<script setup lang="ts">
import type { UserHome, UserMenuTreePublic } from '~/client'
import { UsersService } from '~/client'
import { normalizeMenuPath } from '~/utils/menus'
import { getApiErrorMessage } from '~/utils/session'

defineOptions({ name: 'HomeView' })

interface BehaviorRow {
  date: string
  logins: number
  operations: number
}

interface StatCard {
  key: 'logins1w' | 'logins1m' | 'operations1w' | 'operations1m'
  label: string
  value: number
  change: number
}

interface FrequentMenu {
  code: string
  title: string
  icon: string
  to: string
  external: boolean
}

const { t } = useI18n()
const userStore = useUserStore()

const {
  data: homeData,
  status,
  error,
  refresh,
} = useAsyncData('home-dashboard', () => UsersService.readUserHome())

// 页面被 KeepAlive 缓存：离开再回来时刷新一次，避免统计停留在旧数据。
let activatedOnce = false
onActivated(() => {
  if (!activatedOnce) {
    activatedOnce = true
    return
  }
  void refresh()
})

const home = computed<UserHome>(() => homeData.value ?? {})
const loading = computed(() => status.value === 'pending' && !homeData.value)
const loadError = computed(() => (status.value === 'error' ? getApiErrorMessage(error.value) : ''))

const displayName = computed(() =>
  userStore.user?.full_name || userStore.user?.email || '',
)

// 环比由前端计算；上一周期为 0 时显示 0%。
function ratio(current: number | undefined, previous: number | undefined): number {
  const currentValue = current ?? 0
  const previousValue = previous ?? 0
  if (previousValue === 0) return 0
  return ((currentValue - previousValue) / previousValue) * 100
}

function formatRatio(value: number): string {
  const rounded = Math.round(value)
  return `${rounded > 0 ? '+' : ''}${rounded}%`
}

function ratioClass(value: number): string {
  if (value > 0) return 'text-success'
  if (value < 0) return 'text-error'
  return 'text-muted'
}

const stats = computed<StatCard[]>(() => [
  {
    key: 'logins1w',
    label: t('home.recent1wLogins'),
    value: home.value.logins_1w ?? 0,
    change: ratio(home.value.logins_1w, home.value.previous_logins_1w),
  },
  {
    key: 'operations1w',
    label: t('home.recent1wOperations'),
    value: home.value.operations_1w ?? 0,
    change: ratio(home.value.operations_1w, home.value.previous_operations_1w),
  },
  {
    key: 'logins1m',
    label: t('home.recent1mLogins'),
    value: home.value.logins_1m ?? 0,
    change: ratio(home.value.logins_1m, home.value.previous_logins_1m),
  },
  {
    key: 'operations1m',
    label: t('home.recent1mOperations'),
    value: home.value.operations_1m ?? 0,
    change: ratio(home.value.operations_1m, home.value.previous_operations_1m),
  },
])

function behaviorRows(rows: UserHome['behavior_1w']): BehaviorRow[] {
  return (rows ?? []).map(row => ({
    date: row.date,
    logins: row.logins ?? 0,
    operations: row.operations ?? 0,
  }))
}

const behavior1w = computed(() => behaviorRows(home.value.behavior_1w))
const behavior1m = computed(() => behaviorRows(home.value.behavior_1m))

function hasBehavior(rows: BehaviorRow[]): boolean {
  return rows.some(row => row.logins > 0 || row.operations > 0)
}

const chartCategories = computed<Array<{ key: 'logins' | 'operations', label: string }>>(() => [
  { key: 'logins', label: t('home.logins') },
  { key: 'operations', label: t('home.operations') },
])

function menusByCode(menus: UserMenuTreePublic[]): Map<string, UserMenuTreePublic> {
  const map = new Map<string, UserMenuTreePublic>()
  const walk = (items: UserMenuTreePublic[]) => {
    for (const item of items) {
      map.set(item.code, item)
      walk(item.children ?? [])
    }
  }
  walk(menus)
  return map
}

const menuIndex = computed(() => menusByCode(userStore.menus))

// 只渲染当前用户可见（后端已按权限过滤）且能直达的菜单。
const frequentMenus = computed<FrequentMenu[]>(() => {
  const result: FrequentMenu[] = []
  for (const item of home.value.menus ?? []) {
    const menu = menuIndex.value.get(item.menu)
    if (!menu) continue
    if ((menu.menu_item_type === 'tab' || menu.menu_item_type === 'iframe') && menu.path?.trim()) {
      result.push({
        code: menu.code,
        title: menu.title,
        icon: menu.icon || 'i-lucide-circle',
        to: normalizeMenuPath(menu.path),
        external: false,
      })
    }
    else if (menu.menu_item_type === 'link' && menu.url) {
      result.push({
        code: menu.code,
        title: menu.title,
        icon: menu.icon || 'i-lucide-external-link',
        to: menu.url,
        external: true,
      })
    }
  }
  return result
})
</script>

<template>
  <div class="space-y-6 p-6">
    <UCard>
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-3">
          <UIcon
            name="i-lucide-house"
            class="size-6 shrink-0 text-primary"
          />
          <h1 class="text-lg font-semibold text-highlighted">
            {{ t('home.welcome', { name: displayName }) }}
          </h1>
        </div>
        <UButton
          icon="i-lucide-refresh-cw"
          color="neutral"
          variant="outline"
          :aria-label="t('home.refresh')"
          :loading="status === 'pending'"
          @click="refresh()"
        />
      </div>
    </UCard>

    <div
      v-if="loading"
      class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
    >
      <USkeleton
        v-for="index in 4"
        :key="index"
        class="h-28 w-full"
      />
    </div>

    <UAlert
      v-else-if="loadError"
      color="error"
      icon="i-lucide-circle-alert"
      :title="t('home.loadFailed')"
      :description="loadError"
    >
      <template #actions>
        <UButton
          color="error"
          variant="outline"
          size="xs"
          :label="t('common.retry')"
          @click="refresh()"
        />
      </template>
    </UAlert>

    <template v-else>
      <section>
        <h2 class="mb-3 text-base font-semibold text-highlighted">
          {{ t('home.behaviorStats') }}
        </h2>
        <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <UCard
            v-for="stat in stats"
            :key="stat.key"
          >
            <div class="flex items-start justify-between gap-2">
              <div>
                <p class="text-sm text-muted">
                  {{ stat.label }}
                </p>
                <p
                  class="mt-2 text-3xl font-semibold text-highlighted"
                  :data-testid="`home-stat-${stat.key}`"
                >
                  {{ stat.value }}
                </p>
              </div>
              <span
                class="text-sm font-medium"
                :class="ratioClass(stat.change)"
                :data-testid="`home-ratio-${stat.key}`"
              >
                {{ formatRatio(stat.change) }}
              </span>
            </div>
          </UCard>
        </div>
      </section>

      <section>
        <h2 class="mb-3 text-base font-semibold text-highlighted">
          {{ t('home.frequentMenus') }}
        </h2>
        <UCard>
          <div
            v-if="frequentMenus.length"
            class="flex flex-wrap gap-2"
          >
            <UButton
              v-for="menu in frequentMenus"
              :key="menu.code"
              :to="menu.to"
              :target="menu.external ? '_blank' : undefined"
              :icon="menu.icon"
              :label="menu.title"
              color="neutral"
              variant="outline"
            />
          </div>
          <p
            v-else
            class="text-sm text-muted"
            data-testid="home-menus-empty"
          >
            {{ t('home.noMenus') }}
          </p>
        </UCard>
      </section>

      <section>
        <h2 class="mb-3 text-base font-semibold text-highlighted">
          {{ t('home.behaviorTrend') }}
        </h2>
        <div class="grid gap-4 lg:grid-cols-2">
          <UCard :title="t('home.behaviorTrend1w')">
            <UChart
              v-if="hasBehavior(behavior1w)"
              type="line"
              :data="behavior1w"
              index="date"
              :categories="chartCategories"
              curve="monotone"
              :points="true"
              legend
              :height="300"
              :aria-label="t('home.behaviorTrend1w')"
            />
            <p
              v-else
              class="flex h-[300px] items-center justify-center text-sm text-muted"
              data-testid="home-behavior-1w-empty"
            >
              {{ t('home.noBehavior') }}
            </p>
          </UCard>
          <UCard :title="t('home.behaviorTrend1m')">
            <UChart
              v-if="hasBehavior(behavior1m)"
              type="line"
              :data="behavior1m"
              index="date"
              :categories="chartCategories"
              curve="monotone"
              :points="true"
              legend
              :height="300"
              :aria-label="t('home.behaviorTrend1m')"
            />
            <p
              v-else
              class="flex h-[300px] items-center justify-center text-sm text-muted"
              data-testid="home-behavior-1m-empty"
            >
              {{ t('home.noBehavior') }}
            </p>
          </UCard>
        </div>
      </section>
    </template>
  </div>
</template>
