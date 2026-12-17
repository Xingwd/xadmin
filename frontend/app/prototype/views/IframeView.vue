<script setup lang="ts">
// PROTOTYPE —— iframe 菜单的渲染目标。两条路共用同一个组件：混进来的是 URL，不是组件名。
defineProps<{ url: string }>()
</script>

<template>
  <div class="rounded-lg border border-default p-2">
    <div class="mb-2 text-xs text-muted">
      iframe src = <code>{{ url }}</code>
    </div>
    <iframe
      :src="url"
      class="h-64 w-full rounded border border-default"
      referrerpolicy="no-referrer"
    />
  </div>
</template>
