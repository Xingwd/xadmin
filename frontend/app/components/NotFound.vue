<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    statusCode?: number
    heading?: string
    description?: string
    detail?: string
    to?: string
  }>(),
  {
    statusCode: 404,
    heading: '',
    description: '',
    detail: '',
    to: '',
  },
)

const { t } = useI18n()
const emit = defineEmits<{
  home: []
}>()

const resolvedHeading = computed(() => props.heading || t('notFound.heading'))
const resolvedDescription = computed(
  () => props.description || t('notFound.description'),
)
</script>

<template>
  <div
    data-testid="not-found"
    class="flex min-h-svh flex-col items-center justify-center p-4 text-center"
  >
    <span class="text-6xl font-bold leading-none text-highlighted md:text-8xl">
      {{ props.statusCode }}
    </span>
    <span class="mt-2 text-2xl font-bold text-highlighted">{{ resolvedHeading }}</span>

    <p class="mt-4 max-w-sm text-lg text-muted">{{ resolvedDescription }}</p>
    <p v-if="props.detail" class="mt-2 max-w-sm text-sm text-dimmed">{{ props.detail }}</p>

    <UButton
      v-if="props.to"
      :to="props.to"
      class="mt-6"
      icon="i-lucide-house"
      :label="t('notFound.backHome')"
    />
    <UButton
      v-else
      class="mt-6"
      icon="i-lucide-house"
      :label="t('notFound.backHome')"
      @click="emit('home')"
    />
  </div>
</template>
