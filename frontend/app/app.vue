<script setup lang="ts">
// PROTOTYPE —— 应用外壳：两条路共用。NuxtLayout 提供 prototype-shell（侧边菜单）。
useHead({ title: 'PROTOTYPE · 菜单 → 路由对比' })
</script>

<template>
  <UApp>
    <NuxtLayout>
      <NuxtPage />
    </NuxtLayout>
  </UApp>
</template>
