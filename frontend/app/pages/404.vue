<script setup lang="ts">
// PROTOTYPE —— 404。两条路都准备落到这里，便于对比「未注册路由」的语义。
definePageMeta({ layout: 'prototype-shell' })
</script>

<template>
  <UAlert
    color="error"
    icon="i-lucide-circle-slash"
    title="404 页面"
    :description="`原始路径：${$route.query.from ?? $route.fullPath}`"
  />
</template>
