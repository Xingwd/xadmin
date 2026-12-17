<script setup lang="ts">
// PROTOTYPE —— 方案 (a)：单个 catch-all 页面。
// 按 slug 查「后端菜单」，命中后从显式注册表取组件。
//
import IframeView from '~/prototype/views/IframeView.vue'

definePageMeta({ layout: 'prototype-shell' })

const route = useRoute()
const path = computed(() => {
  const slug = route.params.slug
  return '/' + (Array.isArray(slug) ? slug.join('/') : (slug ?? ''))
})

const identity = useProtoIdentity()
const { data: menus, status } = await useAsyncData(
  'proto-a-menus',
  () => protoMenusFor(identity.value),
  { server: false, watch: [identity] },
)

const index = computed(() => protoFlatten(menus.value ?? []))
const menu = computed(() => index.value.get(path.value))

const asyncView = shallowRef<Component | null>(null)

watch(menu, () => {
  if (!menu.value) {
    asyncView.value = null
    protoProbe('a', 'menu-missing', { path: path.value, registered: [...index.value.keys()] })
    return
  }
  protoProbe('a', 'menu-resolved', {
    path: path.value,
    code: menu.value.code,
    component: menu.value.component,
  })
  const loader = menu.value.component ? PROTO_REGISTRY[menu.value.component] : undefined
  asyncView.value = loader ? defineAsyncComponent(loader) : null
}, { immediate: true })

onMounted(() => protoProbe('a', 'catch-all-mounted', { path: path.value }))
</script>

<template>
  <div>
    <div class="mb-4 rounded-lg border border-dashed border-default p-4 text-sm text-muted">
      <strong>(a) catch-all</strong> · slug = <code>{{ path }}</code> ·
      菜单 = <code>{{ menu?.code ?? '未命中' }}</code> ·
      组件来源 = <code>defineAsyncComponent(注册表 loader)</code>
    </div>

    <div
      v-if="status === 'pending'"
      class="text-muted"
    >
      菜单加载中…
    </div>
    <UAlert
      v-else-if="!menu"
      color="error"
      icon="i-lucide-map-pin-off"
      title="404：菜单里没有这个路径"
      :description="`已注册：${[...index.keys()].join(', ') || '（空）'}`"
    />
    <IframeView
      v-else-if="menu.menu_item_type === 'iframe' && menu.url"
      :url="menu.url"
    />
    <UAlert
      v-else-if="!menu.component"
      color="warning"
      icon="i-lucide-link"
      title="这个菜单没有组件"
      :description="`menu_item_type=${menu.menu_item_type} url=${menu.url ?? ''}`"
    />
    <UAlert
      v-else-if="!PROTO_REGISTRY[menu.component]"
      color="error"
      icon="i-lucide-puzzle"
      title="注册表里没有这个组件名"
      :description="menu.component"
    />
    <component
      :is="asyncView"
      v-else
    />
  </div>
</template>
