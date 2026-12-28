<script setup lang="ts">
import { lucideIconNames } from '#lucide-icons'

const props = defineProps<{
  modelValue?: string | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string | null]
}>()

const { t } = useI18n()

const open = ref(false)
const keyword = ref('')

const allIcons = lucideIconNames.map((name) => `i-lucide-${name}`)
const filteredIcons = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const list = kw ? allIcons.filter((name) => name.includes(kw)) : allIcons
  return list.slice(0, 120)
})

const currentIcon = computed(() => props.modelValue || '')

function selectIcon(icon: string) {
  emit('update:modelValue', icon)
  open.value = false
}

function clearIcon() {
  emit('update:modelValue', null)
  open.value = false
}
</script>

<template>
  <UPopover v-model:open="open">
    <UButton
      color="neutral"
      variant="outline"
      block
      class="justify-between"
      data-testid="menu-icon-picker-button"
    >
      <span class="flex min-w-0 items-center gap-2">
        <UIcon v-if="currentIcon" :name="currentIcon" class="size-4 shrink-0" />
        <span class="truncate" :class="currentIcon ? '' : 'text-dimmed'">
          {{ currentIcon || t('menus.fields.iconPlaceholder') }}
        </span>
      </span>
      <UIcon name="i-lucide-chevron-down" class="size-4 shrink-0 text-dimmed" />
    </UButton>

    <template #content>
      <div class="w-80 p-2" data-testid="menu-icon-picker">
        <UInput
          v-model="keyword"
          icon="i-lucide-search"
          :placeholder="t('menus.fields.iconPlaceholder')"
          class="w-full"
          data-testid="menu-icon-search-input"
        />
        <div class="mt-2 grid max-h-64 grid-cols-8 gap-1 overflow-y-auto">
          <UTooltip v-for="icon in filteredIcons" :key="icon" :text="icon">
            <button
              type="button"
              class="flex size-8 items-center justify-center rounded-md hover:bg-elevated"
              :class="icon === currentIcon ? 'bg-primary/10 text-primary' : 'text-default'"
              :aria-label="icon"
              @click="selectIcon(icon)"
            >
              <UIcon :name="icon" class="size-4" />
            </button>
          </UTooltip>
        </div>
        <div class="mt-2 flex justify-end">
          <UButton
            size="xs"
            color="neutral"
            variant="ghost"
            :label="t('Reset')"
            data-testid="menu-icon-clear-button"
            @click="clearIcon"
          />
        </div>
      </div>
    </template>
  </UPopover>
</template>
