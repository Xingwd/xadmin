<script setup lang="ts">
import type { Component } from 'vue'
import MenuIframeView from '~/components/MenuIframeView.vue'
import { resolveViewComponent } from '~/utils/view-registry'

const { t } = useI18n()
const route = useRoute()
const { menus } = useMenus()

// The catch-all page owns every authenticated path. A path is reachable only
// when the current user's visible menu tree contains a tab/iframe menu for it.
definePageMeta({ layout: 'default' })

const matchedRoute = computed(() => findMenuRoute(menus.value, route.path))

const resolvedView = computed<Component | null>(() => {
  const match = matchedRoute.value
  if (!match) return null
  if (match.kind === 'iframe') return MenuIframeView
  if (match.kind === 'tab' && match.componentKey) {
    return resolveViewComponent(match.componentKey)
  }
  return null
})

const isNotFound = computed(() => matchedRoute.value === null || resolvedView.value === null)

const pageTitle = computed(() => matchedRoute.value?.menu.title ?? t('app.title'))

useSeoMeta({ title: () => `${pageTitle.value} - ${t('app.title')}` })
</script>

<template>
  <component :is="resolvedView" v-if="resolvedView" :key="route.path" />
  <NotFound v-else-if="isNotFound" to="/" />
</template>
