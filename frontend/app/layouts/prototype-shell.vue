<script setup lang="ts">
// PROTOTYPE —— 两条路共用的外壳。菜单数据同样来自「后端」，证明 (a)/(b) 只是路由层差异。
const identity = useProtoIdentity()
const route = useRoute()
const prefix = computed(() => (route.path.startsWith('/b') ? '/b' : '/a'))

const { data: menus } = await useAsyncData(
  'proto-shell-menus',
  () => protoMenusFor(identity.value),
  { server: false, watch: [identity] },
)

const items = computed(() => {
  const out: Array<{ label: string, to?: string, url?: string, icon?: string }> = []
  const walk = (list: ProtoMenu[]) => {
    for (const menu of list) {
      if ((menu.menu_item_type === 'tab' || menu.menu_item_type === 'iframe') && menu.path) {
        out.push({ label: menu.title, icon: menu.icon ?? undefined, to: `${prefix.value}/${menu.path}` })
      }
      else if (menu.menu_item_type === 'link' && menu.url) {
        out.push({ label: menu.title, icon: menu.icon ?? undefined, url: menu.url })
      }
      if (menu.children.length) walk(menu.children)
    }
  }
  walk(menus.value ?? [])
  return out
})
</script>

<template>
  <div class="flex gap-6">
    <aside class="w-52 shrink-0">
      <div class="mb-1 text-sm font-semibold text-highlighted">
        XAdmin <span class="text-xs font-normal text-muted">prototype</span>
      </div>
      <div class="mb-3 text-xs text-muted">
        方案 <code>{{ prefix }}</code> · 身份 <code>{{ identity }}</code>
      </div>
      <ul class="space-y-1">
        <li
          v-for="item in items"
          :key="item.label"
        >
          <a
            v-if="item.url"
            :href="item.url"
            target="_blank"
            class="flex items-center gap-2 rounded px-2 py-1 text-sm text-muted hover:bg-elevated"
          >
            <UIcon
              :name="item.icon ?? 'i-lucide-link'"
              class="size-4"
            />
            {{ item.label }}
            <UIcon
              name="i-lucide-external-link"
              class="size-3"
            />
          </a>
          <NuxtLink
            v-else
            :to="item.to!"
            class="flex items-center gap-2 rounded px-2 py-1 text-sm text-default hover:bg-elevated"
            active-class="bg-elevated text-primary"
          >
            <UIcon
              :name="item.icon ?? 'i-lucide-file'"
              class="size-4"
            />
            {{ item.label }}
          </NuxtLink>
        </li>
      </ul>
      <NuxtLink
        to="/lab"
        class="mt-6 block text-xs text-muted underline"
      >
        ← 控制台
      </NuxtLink>
    </aside>
    <main class="min-w-0 flex-1">
      <slot />
    </main>
  </div>
</template>
