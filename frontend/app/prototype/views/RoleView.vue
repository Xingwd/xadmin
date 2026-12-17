<script setup lang="ts">
// PROTOTYPE —— 第二个真实页面组件，用来观察 chunk 是否各自独立。
const mounts = useState<number>('mounts-roles', () => 0)
onMounted(() => {
  mounts.value++
  protoProbe('page', 'role-view-mounted', { mounts: mounts.value })
})
</script>

<template>
  <div class="rounded-lg border border-default p-6">
    <h2 class="text-xl font-semibold text-highlighted">
      角色管理 <span class="text-sm font-normal text-muted">system.roles</span>
    </h2>
    <p class="mt-3 text-sm text-muted">
      挂载次数 = {{ mounts }}
    </p>
  </div>
</template>
