# 研究：角色↔权限树形勾选组件在新栈的实现

> 研究票：[#30](https://github.com/Xingwd/xadmin/issues/30) · 日期：2026-12-16 · 基线：本仓库 `develop` 的旧前端（Element Plus 2.9）+ 新栈目标（Nuxt + Nuxt UI v4）
>
> 所有结论均指向一手来源：官方文档 Markdown 源、组件源码、npm registry 元数据、GitHub API 的仓库/许可证/发布记录。二手博客与聚合站一律未采信。

## 结论（先给答案）

**用 Nuxt UI 内置的 `UTree` + `#item-leading` 槽塞 `UCheckbox`。不自建，不引第三方树库。**

- `UTree` 原生覆盖旧 `el-tree` 的这套语义：`multiple`（多选）、`propagateSelect`（勾父连带勾子）、`bubbleSelect`（勾子回填父）、`isIndeterminate`（半选，已算好通过插槽暴露）、`v-model`（`update:modelValue`）。
- 权限按 `menu_title` 分组是**平铺分组、无真实层级**，但**两层结构刚好够用**：组节点 = 批量勾选按钮，叶子 = 真实权限。视觉上像树、语义上只是一次分组，这在本场景是可接受的（详见 §5）。
- 许可证：`@nuxt/ui` 是 **MIT**（`LICENSE.md`：*MIT License, Copyright (c) 2023 Nuxt*），仓库本身也是 MIT，兼容。
- 唯一需要记录的风险：`UTree` 本身**没有** Alpha 徽章，但它底下的 Reka UI `Tree` primitive **标着 Alpha**，且 v3 alpha 正在重排 Tree 的 API。属「接受并记录」级别，不构成阻塞。

---

## 1. 现状：旧实现到底在做什么

### 1.1 代码事实

`frontend/src/views/system/role/popupForm.vue`（旧栈）：

- 目录来自 `PermissionsService.readPermissionOptions()`（`GET /permissions/options`），**在客户端**按 `permission.menu_title` 用 `Map` 聚合成两层结构：
  - 组节点 `{ id: 'group:' + groupTitle, label: groupTitle, children: [...] }`
  - 叶子节点 `{ id: permission.id, label: permission.title }`
- `el-tree` 只设了 `show-checkbox`、`node-key="id"`、`:default-expand-all="true"`、`:default-checked-keys`，**没有传 `check-strictly`**。
- 取勾选：`getCheckedKeys().filter((key): key is number => typeof key === 'number')`——**字符串组 id 被丢弃**，提交的永远是真实权限主键。
- 重置：`treeKey = uuid()` 强制重建组件，让 `default-checked-keys` 重新生效。
- 失败守卫：`isPermissionTreeReady()` 在目录未加载完成时返回 `false`，`role/index.vue` 据此把 `permissionIds` 置 `null`，**跳过** `replaceRolePermissions`，避免把角色权限清空。

### 1.2 el-tree 的默认级联语义（一手依据）

Element Plus 官方 API 表（<https://element-plus.org/en-US/component/tree.html>）：

> `check-strictly` — "whether checked state of a node not affects its father and child nodes when `show-checkbox` is true"，默认 **`false`**。

**所以旧实现实际跑的是默认的父子联动**（勾父 → 勾全部子；子全勾 → 父变勾；部分勾 → 父半选）。票面说「父子级联行为由 `check-strictly` 控制」在机制上没错，但必须说清楚：**代码里根本没设这个开关，跑的是默认值 `false`**。这是本研究中需要纠正的一处事实。

`getHalfCheckedKeys()` 也存在，但旧实现没用——因为组节点不是权限，半选状态没有提交价值。

### 1.3 哪些是业务语义，哪些只是组件细节

| 行为 | 归类 | 说明 |
| --- | --- | --- |
| 授权状态的唯一真相是**权限 id 的平铺集合** | 业务语义 | `PUT /roles/{id}/permissions` 收 `permission_ids: int[]`；前端 `role/index.vue` 调 `RolesService.replaceRolePermissions`；后端 `crud/role.py::set_role_permissions` 直接 `role.permissions = [...]` 整体替换 |
| 勾父节点 = 勾选该组全部子项 | **便捷操作**，非授权语义 | 组节点 id 是 `group:*` 字符串，从不进入 payload |
| 半选状态 | 纯视觉 | 不提交，后端无对应概念 |
| 按 `menu_title` 分组 | 展示分组 | 见 §2 |
| 目录加载失败不清空权限 | 业务语义 | 防误删；新实现必须保留等价守卫 |
| `default-expand-all`、`:key="uuid()"` 重建、`node-key` | 组件细节 | 换组件后自然消失 |
| 未分组项落到「未分组」桶 | 展示语义 | `t('system.permissions.Ungrouped')`，即 `menu_id` 为空的 UI-only 权限 |

### 1.4 当前数据的实际形状

`backend/app/core/permissions.py`：18 个系统权限，`menu_code` 只有 5 个取值——`system.menus`(4)、`system.permissions`(4)、`system.roles`(4)、`system.users`(4)、`system.operation-logs`(2)。再加管理员自建的 UI-only 权限（`PermissionOrigin.custom`），它们通常没有 `menu_id`，会落进「未分组」。

**结论：这是一份最多 6 组、每组 0–4 项、总条目十几到几十条的清单。树深恒为 2，组节点不可授权。**

---

## 2. 领域约束：这个「树」不是树

### 2.1 权限目录是平铺的

- `GLOSSARY.md`：**Permission** 是「授权的最小单位」；**Permission Catalog** 是「全部 Permission 的集合」。术语表里**没有**任何权限层级、父子、继承概念，并把 `节点` 列入 `_Avoid_`。
- `docs/adr/0001-canonical-rbac.md`：`User — Role — Permission` 三实体 + 关联表；`Menu` 是「独立的、纯展示的导航实体」。ADR 中唯一构成树的实体是 **Menu**（`backend/app/models/menu.py` 的 `parent_id` 自引用），不是 Permission。
- `backend/app/core/permissions.py::PermissionSpec` 的 docstring 是决定性的一句：

  > `menu_code` is only a display grouping hint used by the role assignment UI. It is not part of authorization.

- `Permission.menu_id` 是**可空外键**，只为取标题：`backend/app/api/routes/permissions.py::_menu_title` 用它查 Menu 标题并塞进 `PermissionOption.menu_title`；Menu 被删时 `crud/permission.py::clear_menu_grouping` 把 `menu_id` 置空。**Permission 之间没有父子关系。**

### 2.2 因此树的层级是"展示层级"

- 勾选组节点不产生任何「组级授权」：组只是一个批量勾选按钮。
- 组内权限**互相独立**：持有 `system:role:read` 不代表能读 `system:user:read`。
- 组节点只有全选 / 半选两种显示，**不承载任何领域状态**，且从不进入提交。

W3C APG 对 tree view 的定义是「presents a hierarchical list」（<https://www.w3.org/WAI/ARIA/apg/patterns/treeview/>）。严格说，把平铺分组塞进 `role="tree"` 提供的是一个视觉层级而非领域层级。**但**：这是后台管理里的常见做法，旧系统已如此，用户认知已建立，且分组确实是"容器-成员"关系——所以**保留两层树是可接受的**，写在这里只是记录"不要把它当成授权语义"。

---

## 3. `UTree` 能力核验（逐条对照官方文档与源码）

### 3.1 存在性与版本

- 官方文档：<https://ui.nuxt.com/docs/components/tree>（Markdown 源：<https://ui.nuxt.com/raw/docs/components/tree.md>）。
- 源码：<https://github.com/nuxt/ui/blob/v4/src/runtime/components/Tree.vue>。
- 首次发布：`CHANGELOG.md` 里 **3.0.0-beta.1**（2025-02-28）的 `**Tree:** new component (#3180)`。
- 复选框示例：**4.1.0**（2025-10-23）的 `**Tree:** add global event handlers and checkbox example (#5195)`；文档小节标题即 `### With checkbox in items 4.1+`。
- 已发布包确认：`@nuxt/ui@4.13.2` 的 tarball 内含 `package/dist/runtime/components/Tree.vue`。

### 3.2 能力清单（逐条核实）

| 能力 | 文档原文 / 源码依据 | 结论 |
| --- | --- | --- |
| `multiple` 多选 | 文档 API：`multiple?: M`；*"Whether multiple options can be selected or not."* | ✅ |
| `v-model` / `update:modelValue` | API：`modelValue?: M extends true ? T[number][] : T[number]`；emits 为 `TreeRootEmits`（`Tree.vue` 里 `defineEmits<TreeEmits<T, M>>()`，`TreeEmits = TreeRootEmits`） | ✅ 但**值是 item 对象数组，不是 id**（见 §4.3） |
| `propagateSelect`（勾父连带勾子） | API：*"When `true`, selecting parent will select the descendants. Requires `multiple` to be `true`."*；Reka `TreeRoot.vue` 的 `onSelect` 分支：`if (props.propagateSelect && props.multiple && Array.isArray(modelValue.value))` → `const children = getDescendants(val, props.getChildren)`，勾选时 `modelValue.value = [...modelValue.value, ...children]`，取消时把这些后代过滤掉 | ✅ **勾父 = 勾全部后代；取消父 = 取消全部后代** |
| `bubbleSelect`（勾子回填父） | API：*"When `true`, selecting children will update the parent state."*；Reka `handleBubbleSelect`：若某节点的**全部**子节点都在 `modelValue` 里则把父加入，否则把父移除，并递归向上 | ✅ **全选才置父；部分选则父不置（由 `isIndeterminate` 表达）** |
| `isIndeterminate`（半选） | `TreeItem.vue` 计算属性：`bubbleSelect` 且有子节点时 =「有后代被选 **且** 不是全部被选」；`propagateSelect` 且自身已选且有子节点时 =「不是全部后代被选」；两种都没开则 `undefined`。`Tree.vue` 把它作为槽参 `indeterminate` 透传给 `item-leading` / `item` / `item-label` 等所有槽 | ✅ 已算好，直接渲染 |
| 自定义勾选外观 | 文档示例 `### With checkbox in items`：`#item-leading` 槽里放 `<UCheckbox :model-value="indeterminate ? 'indeterminate' : selected" tabindex="-1" @change="handleSelect" @click.stop />` | ✅ 官方就有这个用法 |
| 展开/折叠 | `expanded` / `defaultExpanded` / 每个 item 的 `defaultExpanded`；`handleToggle` 槽参；`toggle` 事件 | ✅ |
| 键盘与无障碍 | 基于 WAI-ARIA Tree 模式（Reka 文档 Features：*"Focus is fully managed. Full keyboard navigation."*），`ArrowUp/Down` 移焦点、`Right/Left` 展开折叠、`Enter/Space` 选中 | ✅ |

### 3.3 与 el-tree 的语义对照

| 语义 | `el-tree`（旧实现，`check-strictly=false`） | `UTree`（`multiple` + `propagate-select` + `bubble-select`） |
| --- | --- | --- |
| 勾父 → 勾全部子 | 默认行为 | `propagateSelect` |
| 子全勾 → 父勾 | 默认行为 | `bubbleSelect` |
| 部分勾 → 父半选 | `getHalfCheckedKeys()` | `isIndeterminate`（槽参，只读） |
| 取勾选集合 | `getCheckedKeys()` → 过滤掉字符串组 id | `v-model` → 过滤掉非数字 id |
| 初始勾选 | `default-checked-keys` | `v-model` 预置（item 对象） |
| 重置 | `:key="uuid()"` 重建 | 直接改 `v-model` 的数组 |

**这是一一对应的。** 唯一形态差异：el-tree 内置复选框外观，`UTree` 不内置，需要自己往 `#item-leading` 槽里放一个 `UCheckbox`——这是很薄的一层模板，且 `isIndeterminate` 已经算好。

### 3.4 需要纠正的两处细节

1. **槽名是 `#item-leading`，不是 `#item`。** 官方示例用 `#item-leading`（只替换行首，保留默认的 label / 折叠箭头）；`#item` 会替换**整行**内容，得自己重画折叠箭头与缩进，不建议。
2. **`v-model` 收的是 item 对象，不是 id。** 文档示例 `const value = ref<(typeof items)>([])` 即为对象数组；Reka 内部用 `getKey` 把对象映射成 key 来比较。所以初始化时要把 `role.permissions` 的 id 映射回 `items` 里的**同一批对象引用**，提交时再过滤出数字 id。

---

## 4. 具体实现方案

### 4.1 数据结构

沿用旧实现的客户端分组，只在两点上加信息：给叶子带上 `code`（便于显示/排错），给组节点用 `group:` 前缀 id 以便提交时过滤。

```ts
// 来自 GET /permissions/options
type PermissionOption = {
  id: number
  code: string
  title: string
  menu_title: string | null // 后端已算好，见 _menu_title()
}

type PermissionNode = TreeItem & {
  id: number | string // 叶子 = 权限主键；组 = `group:${menu_title}`
  code?: string
}
```

### 4.2 组件代码

```vue
<script setup lang="ts">
import type { TreeItem } from '@nuxt/ui'

const props = defineProps<{
  options: PermissionOption[]
  /** 角色当前持有的权限 id */
  modelValue: number[]
  /** 权限目录是否已加载成功——沿用旧实现的守卫 */
  ready: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [ids: number[]]
}>()

// 1) 按 menu_title 分组，两层结构
const items = computed<PermissionNode[]>(() => {
  const groups = new Map<string, PermissionNode>()
  for (const option of props.options) {
    const title = option.menu_title || t('system.permissions.Ungrouped')
    if (!groups.has(title)) {
      groups.set(title, {
        id: `group:${title}`,
        label: title,
        defaultExpanded: true,
        children: [],
      })
    }
    groups.get(title)!.children!.push({
      id: option.id,
      label: option.title,
      code: option.code,
    })
  }
  return [...groups.values()]
})

// 2) 权限 id → item 对象（UTree 的 v-model 收对象，不是 id）
const byId = computed(() => {
  const map = new Map<number, PermissionNode>()
  for (const group of items.value) {
    for (const child of (group.children ?? []) as PermissionNode[]) {
      if (typeof child.id === 'number') map.set(child.id, child)
    }
  }
  return map
})

// 3) 本地选中态：v-model 直接绑它；外部 id 变化时同步回来
const selected = ref<PermissionNode[]>([])
watch(
  [() => props.modelValue, byId],
  () => {
    selected.value = props.modelValue
      .map((id) => byId.value.get(id))
      .filter((node): node is PermissionNode => node !== undefined)
  },
  { immediate: true }
)

// 4) 提交：过滤掉 group 节点，只留数字 id
function onSelectionChange(nodes: PermissionNode[]) {
  if (!props.ready) return // 目录未就绪时不覆盖已有授权
  emit(
    'update:modelValue',
    nodes.map((node) => node.id).filter((id): id is number => typeof id === 'number')
  )
}
</script>

<template>
  <UTree
    v-model="selected"
    :items="items"
    :get-key="(item: PermissionNode) => String(item.id)"
    :as="{ link: 'div' }"
    multiple
    propagate-select
    bubble-select
    class="w-full"
    @update:model-value="onSelectionChange"
    @select="(event) => event.detail.originalEvent.type === 'click' && event.preventDefault()"
  >
    <template #item-leading="{ selected: isSelected, indeterminate, handleSelect }">
      <UCheckbox
        :model-value="indeterminate ? 'indeterminate' : isSelected"
        tabindex="-1"
        @change="handleSelect"
        @click.stop
      />
    </template>

    <template #item-label="{ item }">
      <span class="flex flex-col">
        <span>{{ item.label }}</span>
        <span v-if="item.code" class="text-xs text-muted">{{ item.code }}</span>
      </span>
    </template>
  </UTree>
</template>
```

### 4.3 四个必须照抄的细节（否则会坏）

1. **`:as="{ link: 'div' }"`** —— `UCheckbox` 本身渲染成 `button`，默认的 tree 行也是 `button`，嵌套非法。官方示例的 NOTE 明说了这一点。
2. **`@select` 里对 `click` 事件 `preventDefault()`** —— 否则点复选框会同时触发行选中与展开折叠。官方示例原文：`if (e.detail.originalEvent.type === 'click') e.preventDefault()`。注意只拦 `click`，**保留键盘路径**（`keydown` 触发的 select 不被拦截，所以 `Enter`/`Space` 仍能勾选）。
3. **`@click.stop` + `tabindex="-1"` 在 `UCheckbox` 上** —— 前者防止点击冒泡到行（触发折叠），后者让键盘焦点留在 tree 行上，由 Reka 的 roving focus 统一管理。
4. **提交前过滤非数字 id** —— 与旧代码 `typeof key === 'number'` 完全同构。`propagateSelect` 和 `bubbleSelect` 都会把组节点对象放进 `v-model`，不过滤就会把 `group:*` 提交给后端。

### 4.4 保存路径不变

`PUT /roles/{id}/permissions` 收 `permission_ids: number[]`，整体替换。后端零改动。

**保留守卫**：目录加载失败时不提交 `permission_ids`（旧 `isPermissionTreeReady()` → `permissionIds = null` → 跳过 `replaceRolePermissions`）。上面的 `onSelectionChange` 里 `if (!props.ready) return` 与之等价。

---

## 5. 「只有两层，够用吗？」

**够用，而且正是本场景的上限。**

- **组节点永远不可授权**：`Permission` 表里没有"组"这个实体，组名来自 `Menu.title`（`menu_title`）。所以树的第二层以下不存在，也不该存在。
- **组节点只是批量开关**：`propagateSelect` 的语义（勾父连带勾全部后代）在这里退化成"全选本组"，与"给组授权"无关。
- **两层 = 一个天然的 A/B 结构**：`UL > LI(group) > UL > LI(leaf)`。再深一层就会开始暗示"权限有继承"，而这与 ADR-0001 冲突。
- **数据量支持这个判断**：最多 6 组、每组 0–4 项（§1.4）。虚拟化（`virtualize`）、懒加载都不需要。

所以：视觉上像树、语义上只是一次分组。**这个折中是可接受的**，前提是提交时把组节点过滤干净（§4.3 第 4 条）。

### 5.1 如果哪天要丢掉树

等价方案是用 `UCheckboxGroup` × N（每组一个 `<fieldset>` + `<legend>`）——**可提交的状态空间完全相同**（都是权限 id 的任意子集），只是少了"点父节点全选"和"父节点半选"。那是一次纯 UI 简化，不涉及契约变更。当前不采用，因为树是用户已熟悉的形态，且 `UTree` 已能开箱覆盖。

---

## 6. 生态盘点（结论：不需要第三方，仅作存档）

许可一列取自仓库 LICENSE 文件或 npm `license` 字段。本仓库是 **MIT**（根 `LICENSE`），故 **MIT / ISC / BSD / Apache-2.0 兼容**；GPL/AGPL 与商业授权不兼容。

| 方案 | 版本 / 最近发布 | 维护状态 | 许可证 | 为什么不选 |
| --- | --- | --- | --- | --- |
| **Nuxt UI `UTree`** | `@nuxt/ui` 4.13.2 / 2026-12-10 | 活跃（2026-12 仍有 Tree 提交） | **MIT**（Copyright (c) 2023 Nuxt，`LICENSE.md`） | **选它**——栈内、零新依赖、非 Alpha 徽章 |
| Reka UI `TreeRoot` / `TreeItem` | `reka-ui` 2.12.0 / 2026-11-27 | 活跃；v3 alpha 在改 API | **MIT**（Copyright (c) 2023 UnoVue） | 是 `UTree` 的底座，直接用等于自己写样式层 |
| Ark UI Vue `TreeView` | `@ark-ui/vue` 5.40.3 / 2026-12-10 | 活跃 | **MIT** | 另一套 headless 体系（Zag.js）+ 另一套样式来源，为一张表单不值 |
| PrimeVue `Tree` | `primevue` 5.0.6 / 2026-11-27 | 活跃 | **MIT**（`LICENSE.md`：*Copyright (c) 2018-2025 PrimeTek*；npm `license` 字段写的是 `SEE LICENSE IN LICENSE.md`，实际文件内容是 MIT） | `selectionMode="checkbox"` + `propagateUp/Down` 语义最接近，但会带进 PrimeVue 主题体系 |
| shadcn-vue | `unovue/shadcn-vue`，2026-12-11 推送 | 活跃 | **MIT** | registry 68 个组件里**没有 tree**（只有 `checkbox`、`collapsible`） |
| VueUse | `@vueuse/core` 15.x / 2026-11-23 | 活跃 | **MIT** | 纯 composable，无树组件 |
| `@grapoza/vue-tree` | 7.0.4 / 2025-05-24 | 低活跃（109 ★，22 open issues） | **MIT** | 低活跃、非 Tailwind 体系、样式要自己接 |
| `@he-tree/vue` | 2.10.5 / 2026-04-15 | 中活跃（约 63k 下载/月） | **MIT** | 定位是拖拽排序树，README 未把复选列为特性 |
| `vue3-treeselect` | 0.1.10 / **2021-04-13** | ❌ 停止维护 | **MIT** | 5 年未发版 |
| `vue-treeselect` / `@riophae/vue-treeselect` / `v-treeview` | 2018 / 2019 / 2018 | ❌ 已死（Vue 2） | MIT | 排除 |
| `vue-tree-list` | 2.0.1 / 2026-03-06 | 低频 | **ISC** | 定位是增删节点/改名/拖拽 |
| `@headless-tree/core` | 1.8.1 / 2026-11-24 | 活跃 | **MIT** | **只有 React 绑定**（仓库 `packages/` = core / react / docs / sb-react），无 Vue 包 |
| `@tanstack/vue-table` | 9.3.1 / 2026-10-12 | 活跃 | **MIT** | 行选择 + `getSubRows` 能拼树形表格，但引入表格语义，过重 |

**盘点结论**：所有候选许可都兼容，问题在维护状态与设计系统一致性。既然 `UTree` 已覆盖全部所需能力，**没有引入第三方的理由**。

---

## 7. 风险与未决项

### 已确认

- `@nuxt/ui` 许可证：MIT（`LICENSE.md`，Copyright (c) 2023 Nuxt；GitHub API 亦报 `license: MIT`）。v4 起 Pro 与开源版合并，官方 FAQ：*"Nuxt UI and Nuxt UI Pro are now unified into a single, fully open-source and free library"*。
- `UTree` 在文档站侧边栏**无 Alpha/Beta 徽章**（解析 `ui.nuxt.com/docs/components/tree` 的侧边栏徽章表，`tree` 一项徽章为空）。
- `UTree` 的 `multiple` / `propagateSelect` / `bubbleSelect` / `isIndeterminate` / `update:modelValue` 全部核实（§3.2）。

### 需要记录的风险

- **Reka UI 的 Tree primitive 标着 Alpha**（<https://reka-ui.com/docs/components/tree>，正文 `<h1>` 上方有 Alpha 徽章）。`reka-ui@2.12.0` 为当前稳定线，而 `v3.0.0-alpha.0/1` 已在提「Tree composables」「one component per part for lists」。**接受这个风险**：`UTree` 是薄封装，即使底层换 API，改动面也限于 Tree.vue 的适配层；且当前需求（勾一个 id 集合）不会被 API 演化影响语义。
- **未做运行时验证**：本文只核对了文档、源码与包内容，未在隔离环境跑通 `UTree` + `UCheckbox` 的焦点与键盘行为。实现票里应先跑一遍下面三条：
  1. 点复选框只切换勾选、不折叠行；
  2. 点组标题行只折叠/展开、不改变勾选；
  3. `Enter` / `Space` 在 tree 行上能勾选，且焦点不跳走。

---

## 8. 对 #44（决策票）的输入

- **分组方式**：继续在**前端**按 `menu_title` 分组。后端 `/permissions/options` 已返回 `menu_title`（`PermissionOption`），无需新增契约。
- **父子级联语义**：树的两层是**展示层级**，不是授权层级。所谓「勾父」等价于「全选本组」，**不要写进 ADR 当作授权规则**。
- **保存语义**：保持整体替换 `PUT /roles/{id}/permissions`；保留「目录未就绪时不提交」的守卫。
- **组件选型**：`UTree` + `#item-leading` 槽 + `UCheckbox`，不自建、不引第三方。
- **需要同步的测试**：旧 Playwright 用例全部锁死 Element 结构（`.el-tree-node__content` 等），切换即失效；新 e2e 至少覆盖「勾选整组 → 保存 → 重开回显」与「目录加载失败不清空」两条。
