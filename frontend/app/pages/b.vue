<script setup lang="ts">
// PROTOTYPE —— (b) 的外壳路由：pages/ 里的真实页面，name 显式给出，供 addRoute(parent) 挂子路由。
definePageMeta({ name: 'b-shell', layout: 'prototype-shell' })

const bMode = useBMode()
const router = useRouter()
const identity = useProtoIdentity()
const { data: menus } = await useAsyncData(
  'proto-b-menus',
  () => protoMenusFor(identity.value),
  { server: false, watch: [identity] },
)

onMounted(async () => {
  if (bMode.value === 'guarded') {
    if (!isProtoBBooted()) await bootProtoB('b-shell-mounted')
    return
  }
  protoProbe('b', 'naive-boot-at-mounted', {
    path: router.currentRoute.value.fullPath,
    matchedName: String(router.currentRoute.value.name ?? ''),
    hasUsers: router.hasRoute('system.users'),
  })
  await bootProtoB('b-shell-mounted')
  protoProbe('b', 'naive-boot-done', {
    path: router.currentRoute.value.fullPath,
    matchedName: String(router.currentRoute.value.name ?? ''),
    hasUsers: router.hasRoute('system.users'),
  })
})

const registered = computed(() => (menus.value ? protoRegisteredRoutes().map(r => `${r.name}→${r.path}`) : []))
</script>

<template>
  <div>
    <div class="mb-4 rounded-lg border border-dashed border-default p-4 text-sm text-muted">
      <strong>(b) 运行时 addRoute</strong> ·
      mode = <code>{{ bMode }}</code> ·
      $route.name = <code>{{ $route.name }}</code> ·
      已注册 = <code>{{ registered.join(' | ') || '（无）' }}</code>
    </div>
    <NuxtPage />
  </div>
</template>
