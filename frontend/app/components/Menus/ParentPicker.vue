<script setup lang="ts">
import type { TreeItem } from '@nuxt/ui'
import type { MenuTreePublic } from '~/client'

type ParentNode = TreeItem & {
  key: string
  label: string
  menuId: string | null
  children?: ParentNode[]
}

const props = defineProps<{
  menus: MenuTreePublic[]
  excludeIds?: Set<string>
  modelValue: string | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string | null]
}>()

const { t } = useI18n()
const open = ref(false)

const ROOT_KEY = '__parent_root__'

const treeItems = computed<ParentNode[]>(() => {
  const build = (nodes: MenuTreePublic[]): ParentNode[] => {
    const out: ParentNode[] = []
    for (const node of nodes) {
      if (props.excludeIds?.has(node.id)) continue
      // Only directories (menus without an item type) can hold children.
      if (node.menu_item_type) continue
      const children = build(node.children ?? [])
      out.push({
        key: node.id,
        label: `${node.title} (${node.code})`,
        menuId: node.id,
        children: children.length ? children : undefined,
      })
    }
    return out
  }
  return [
    { key: ROOT_KEY, label: t('menus.fields.parentRoot'), menuId: null },
    ...build(props.menus),
  ]
})

function findNodeByMenuId(nodes: ParentNode[], id: string | null): ParentNode | undefined {
  for (const node of nodes) {
    if (node.menuId === id) return node
    const found = findNodeByMenuId(node.children ?? [], id)
    if (found) return found
  }
  return undefined
}

const selectedNode = computed(
  () => findNodeByMenuId(treeItems.value, props.modelValue) ?? treeItems.value[0]!,
)
const selectedLabel = computed(
  () => selectedNode.value?.label ?? t('menus.fields.parentRoot'),
)

function collectKeys(nodes: ParentNode[]): string[] {
  const keys: string[] = []
  for (const node of nodes) {
    keys.push(node.key)
    if (node.children) keys.push(...collectKeys(node.children))
  }
  return keys
}

const expanded = ref<string[]>(collectKeys(treeItems.value))

watch(treeItems, (items) => {
  expanded.value = collectKeys(items)
})

function onSelect(item: ParentNode | undefined) {
  if (!item) return
  emit('update:modelValue', item.menuId)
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
      data-testid="menu-parent-picker-button"
    >
      <span class="truncate">{{ selectedLabel }}</span>
      <UIcon name="i-lucide-chevron-down" class="size-4 shrink-0 text-dimmed" />
    </UButton>

    <template #content>
      <div class="max-h-72 w-72 overflow-y-auto p-2" data-testid="menu-parent-picker">
        <UTree
          :items="treeItems"
          :model-value="selectedNode"
          :expanded="expanded"
          :get-key="(item: ParentNode) => item.key"
          :as="{ root: 'ul', link: 'div' }"
          selection-behavior="replace"
          @update:model-value="(item) => onSelect(item as ParentNode | undefined)"
          @update:expanded="(value: string[]) => (expanded = value)"
        >
          <template #item-label="{ item }">
            <span :class="(item as ParentNode).menuId === modelValue ? 'font-medium text-primary' : ''">
              {{ item.label }}
            </span>
          </template>
        </UTree>
      </div>
    </template>
  </UPopover>
</template>
