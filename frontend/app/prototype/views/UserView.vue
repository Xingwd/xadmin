<script setup lang="ts">
// PROTOTYPE —— 真实页面组件。放在 pages/ 之外：它没有文件路由，只能被注册表/运行时注册引用。
const mounts = useState<number>('mounts-users', () => 0)
onMounted(() => {
  mounts.value++
  protoProbe('page', 'user-view-mounted', { mounts: mounts.value })
})
</script>

<template>
  <div class="rounded-lg border border-default p-6">
    <h2 class="text-xl font-semibold text-highlighted">
      用户管理 <span class="text-sm font-normal text-muted">system.users</span>
    </h2>
    <p class="mt-3 text-sm text-muted">
      这个组件位于 <code>app/prototype/views/UserView.vue</code>，
      <strong>不在</strong> <code>app/pages/</code> 下，所以 Nuxt 不会为它生成路由。
    </p>
    <p class="mt-1 text-sm text-muted">
      挂载次数 = {{ mounts }}
    </p>
  </div>
</template>
