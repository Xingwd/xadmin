<script setup lang="ts">
// PROTOTYPE —— 控制台。所有可观察事实都从这里触发，探针日志实时打印。
definePageMeta({ layout: 'prototype-shell' })

const router = useRouter()
const identity = useProtoIdentity()
const bMode = useBMode()
const log = useProtoLog()

const IDENTITY_OPTIONS = [
  { value: 'admin' as const, label: 'superuser（全部菜单）' },
  { value: 'viewer' as const, label: '受限用户（只有 role:read）' },
]

const target = ref('/system/users')
const scheme = ref<'a' | 'b'>('a')

function go() {
  router.push(`/${scheme.value}${target.value}`)
}

function hardReload() {
  // 真正的硬刷新：整个应用重启，菜单/路由都没了
  window.location.href = `/${scheme.value}${target.value}`
}

function switchIdentity(next: 'admin' | 'viewer') {
  identity.value = next
  protoProbe('lab', 'identity-switched', { to: next })
}

function switchMode(next: 'naive' | 'guarded') {
  bMode.value = next
  protoProbe('lab', 'b-mode-switched', { to: next })
  // 切模式后要让下一次导航重新走引导
  resetProtoB()
}

const routeList = computed(() => {
  return router.getRoutes()
    .map(r => ({ name: String(r.name ?? '—'), path: r.path }))
    .sort((x, y) => x.name.localeCompare(y.name))
})

const { data: menus } = await useAsyncData('lab-menus', () => protoMenusFor(identity.value), {
  server: false,
  watch: [identity],
})
const pages = computed(() => protoFlatten(menus.value ?? []))

const quickLinks = computed(() => [
  `/${scheme.value}/system/users`,
  `/${scheme.value}/system/roles`,
  `/${scheme.value}/system/unknown`,
])
</script>

<template>
  <div class="space-y-6">
    <section>
      <h1 class="text-2xl font-semibold text-highlighted">
        PROTOTYPE · 菜单 → 路由 两条路径
      </h1>
      <p class="mt-1 text-sm text-muted">
        这张页面的所有按钮都只做一件事：制造可观察的事实。日志在下方实时打印，同时打到 console。
      </p>
    </section>

    <section class="grid gap-4 sm:grid-cols-2">
      <UCard>
        <template #header>
          <span class="font-medium">身份（模拟后端按权限过滤菜单）</span>
        </template>
        <div class="flex flex-wrap gap-2">
          <UButton
            v-for="opt in IDENTITY_OPTIONS"
            :key="opt.value"
            :color="identity === opt.value ? 'primary' : 'neutral'"
            :variant="identity === opt.value ? 'solid' : 'outline'"
            size="sm"
            @click="switchIdentity(opt.value)"
          >
            {{ opt.label }}
          </UButton>
        </div>
        <p class="mt-3 text-xs text-muted">
          受限用户看不到 <code>system.users</code> 菜单。两条路都必须落到 404。
        </p>
      </UCard>

      <UCard>
        <template #header>
          <span class="font-medium">(b) 的引导模式</span>
        </template>
        <div class="flex flex-wrap gap-2">
          <UButton
            v-for="m in (['naive', 'guarded'] as const)"
            :key="m"
            :color="bMode === m ? 'primary' : 'neutral'"
            :variant="bMode === m ? 'solid' : 'outline'"
            size="sm"
            @click="switchMode(m)"
          >
            {{ m }}
          </UButton>
        </div>
        <p class="mt-3 text-xs text-muted">
          naive = 培养失败，guarded = 中间件先注册；用硬刷新深链比较两者。
        </p>
      </UCard>
    </section>

    <section>
      <h2 class="mb-3 font-medium text-highlighted">
        导航
      </h2>
      <div class="flex flex-wrap items-end gap-3">
        <USelect
          v-model="scheme"
          :items="[{ label: '(a) catch-all', value: 'a' }, { label: '(b) addRoute', value: 'b' }]"
          class="w-44"
        />
        <UInput
          v-model="target"
          placeholder="/system/users"
          class="w-56"
        />
        <UButton @click="go">
          SPA 导航
        </UButton>
        <UButton
          color="neutral"
          variant="outline"
          @click="hardReload"
        >
          硬刷新深链
        </UButton>
      </div>
      <div class="mt-3 flex flex-wrap gap-2 text-sm">
        <span class="text-muted">快捷：</span>
        <UButton
          v-for="p in quickLinks"
          :key="p"
          size="xs"
          color="neutral"
          variant="ghost"
          @click="router.push(p)"
        >
          {{ p }}
        </UButton>
      </div>
    </section>

    <section class="grid gap-4 sm:grid-cols-2">
      <UCard>
        <template #header>
          <span class="font-medium">菜单命中表（(a) 用它查 slug）</span>
        </template>
        <pre class="overflow-auto text-xs text-muted">{{ JSON.stringify([...pages.entries()].map(([k, v]) => [k, v.code]), null, 2) }}</pre>
      </UCard>
      <UCard>
        <template #header>
          <span class="font-medium">当前 router.getRoutes()</span>
        </template>
        <pre class="max-h-56 overflow-auto text-xs text-muted">{{ JSON.stringify(routeList, null, 2) }}</pre>
      </UCard>
    </section>

    <section>
      <div class="mb-2 flex items-center justify-between">
        <h2 class="font-medium text-highlighted">
          探针日志（{{ log.length }}）
        </h2>
        <UButton
          size="xs"
          color="neutral"
          variant="outline"
          @click="clearProtoLog"
        >
          清空
        </UButton>
      </div>
      <div class="max-h-96 overflow-auto rounded-lg border border-default p-3 font-mono text-xs">
        <div
          v-for="(e, i) in [...log].reverse()"
          :key="i"
          class="border-b border-default py-1 last:border-0"
        >
          <span class="text-primary">[{{ e.scope }}]</span>
          {{ e.event }}
          <span class="text-muted">{{ JSON.stringify(e.detail) }}</span>
        </div>
        <div
          v-if="!log.length"
          class="text-muted"
        >
          还没有事件。
        </div>
      </div>
    </section>
  </div>
</template>
