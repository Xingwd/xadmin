<script setup lang="ts">
const route = useRoute()
const { menus } = useMenus()

const current = computed(() => findMenuRoute(menus.value, route.path))
const url = computed(() => current.value?.menu.url ?? '')
</script>

<template>
  <div class="flex h-[calc(100vh-8rem)] w-full overflow-hidden rounded-lg border border-default">
    <iframe v-if="url" :src="url" class="h-full w-full" :title="current?.menu.title ?? 'iframe'" />
  </div>
</template>
