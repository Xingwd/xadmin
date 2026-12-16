<script setup lang="ts">
const { locale, locales, setLocale, t } = useI18n()
</script>

<template>
  <UApp>
    <div class="flex min-h-screen flex-col items-center justify-center gap-6 bg-default p-6">
      <div class="flex items-center gap-3">
        <UIcon
          name="i-lucide-shield-check"
          class="size-8 text-primary"
        />
        <h1 class="text-2xl font-semibold text-highlighted">
          {{ t('app.name') }}
        </h1>
      </div>

      <p class="text-muted">
        {{ t('app.skeleton') }}
      </p>

      <div class="flex items-center gap-2">
        <UButton
          v-for="item in locales"
          :key="item.code"
          :color="locale === item.code ? 'primary' : 'neutral'"
          :variant="locale === item.code ? 'solid' : 'outline'"
          size="sm"
          @click="setLocale(item.code)"
        >
          {{ item.name }}
        </UButton>
      </div>
    </div>
  </UApp>
</template>
