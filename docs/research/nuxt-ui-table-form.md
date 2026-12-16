# Nuxt UI `UTable` / `UForm` 原生能力边界

> 研究票：[#29](https://github.com/Xingwd/xadmin/issues/29)。本文件的问法以「原生能力边界」为准：
> 项目已定不封装 `xaTable` 这类表格/表单框架，页面之间允许重复。
> 因此本文不再评估「`UTable` 能否承载声明式 `xaTable` 模型」，而是逐项列出原生组件的能力与缺口，
> 回答「哪些原 `xaTable` 能力在原生栈里必须每页手写」。
>
> 基准版本：`@nuxt/ui@4.13.2`（latest，2026-12-10 发布）、`@tanstack/vue-table@8.21.3`（Nuxt UI 的 workspace 依赖）、
> `zod@4.6.7`。源码行号取自 `v4.13.2` / `v8.21.3` tag；文档链接指向 `v4` 分支，内容已与 tag 逐条核对。

## 0. 结论先行

| 问题 | 结论 |
| --- | --- |
| `UTable` 是否够用 | **够用，但「够用」指的是渲染层。** 排序、过滤、分页、选择、展开、列显隐、虚拟化这些能力都在，但全是 TanStack Table 的**状态与行模型**，不是 UI。工具栏按钮、快速搜索、列显隐下拉、分页器、空/错状态文案都要页面自己拼。 |
| 是否必须付费 Pro 组件 | **不需要。红线通过。** v4 起 Nuxt UI 与 Nuxt UI Pro 合并为单一 MIT 包 `@nuxt/ui`；`@nuxt/ui-pro` 在 npm 上已被标记 deprecated 并停止发布。`UTable`、`UForm` 在 v3 时代就属于免费包。 |
| `UForm` + Zod 能力 | 条件校验、跨字段校验、异步校验、错误本地化**都能表达**。差距在「逐字段 API」：没有 `validateField`、`resetFields`、`scrollToField`、按字段关校验、`labelWidth`。 |
| 原生栈里必须每页手写的能力 | 见 [§6 清单](#6-哪些原-xtable-能力必须每页手写)。核心是：查询参数↔后端契约、工具栏与搜索、列显隐菜单、分页器、服务端排序/分页的 manual 接线、行内编辑审批式保存、批量编辑逐行提交、表单值适配（日期/文件/多选 id）。 |

## 1. 先校准问题：`UTable` 的真实形状

issue 正文里「`UTable` 是 `{key, label, sortable, class}` + `#<key>` 插槽」这个描述**与 v4 源码不符**，必须先纠正，
否则会得出错误的「能力不足」判断。

- `UTable` 构建在 **TanStack Table v8** 上，用 `useVueTable` 驱动：
  > "The Table component is built on top of [TanStack Table v8](https://tanstack.com/table/v8) and is powered by the
  > [useVueTable](https://tanstack.com/table/v8/docs/framework/vue/vue-table#usevuetable) composable"
  > — [table.md:21](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L21)，
  > 另见 [Table.vue:237](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L237) 的 `@tanstack/vue-table` 导入。
- `columns` 是 **TanStack `ColumnDef`**，不是自定义 schema：
  > "Use the `columns` prop as an array of [ColumnDef](https://tanstack.com/table/v8/docs/api/core/column-def) objects"
  > — [table.md:84](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L84)
- `TableProps` 的骨架：
  > ```ts
  > export interface TableProps<T extends TableData = TableData> extends TableOptions<T>, TableHTMLAttributes {
  >   as?: any
  >   data?: readonly T[]
  >   columns?: TableColumn<T>[]
  >   caption?: string
  >   meta?: TableMeta<T>
  >   virtualize?: boolean | ...
  >   empty?: string
  >   sticky?: boolean | 'header' | 'footer'
  >   loading?: boolean
  >   loadingColor?: ...
  >   loadingAnimation?: ...
  >   watchOptions?: WatchOptions
  >   globalFilterOptions?: ...
  >   columnFiltersOptions?: ...
  >   // 还有 columnPinningOptions / columnSizingOptions / visibilityOptions /
  >   //     sortingOptions / groupingOptions / expandedOptions / rowSelectionOptions /
  >   //     rowPinningOptions / paginationOptions / facetedOptions
  >   onSelect?: (e: Event, row: TableRow<T>) => void
  >   onHover?: (e: Event, row: TableRow<T> | null) => void
  >   onContextmenu?: ...
  > }
  > ```
  > — [Table.vue:84–216](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L84-L216)
- 每个 feature 同时暴露 **受控 `v-model`** 和 **options 透传**：
  > ```ts
  > const columnVisibilityState = defineModel<VisibilityState>('columnVisibility')  // :340
  > const rowSelectionState     = defineModel<RowSelectionState>('rowSelection')      // :344
  > const sortingState          = defineModel<SortingState>('sorting')                // :346
  > const expandedState         = defineModel<ExpandedState>('expanded')              // :348
  > const paginationState       = defineModel<PaginationState>('pagination')          // :349
  > ```
  > — [Table.vue:340–349](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L340-L349)
- `UTable` 只内置了 4 个 row model，**没有** `getPaginationRowModel`：
  > ```ts
  > getCoreRowModel: getCoreRowModel(),          // :365
  > getFilteredRowModel: getFilteredRowModel(),  // :369
  > getSortedRowModel: getSortedRowModel(),      // :384
  > getExpandedRowModel: getExpandedRowModel(),  // :389
  > ```
  > — [Table.vue:365–389](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L365-L389)；
  > 客户端分页必须由调用方通过 `paginationOptions.getPaginationRowModel` 传入，见
  > [table.md:598–604](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L598-L604)。

## 2. `UTable` 逐项能力矩阵

标记含义：**原生** = 组件暴露 prop/`v-model`/slot，无需自己实现交互；**半原生** = 有底层状态与 API，但 UI
或接线要自己写；**手写** = 组件完全不提供，页面自建；**不支持** = 当前版本没有该能力。

| 能力 | 状态 | 依据 |
| --- | --- | --- |
| 服务端分页 | **半原生**（`manualPagination` + `rowCount`/`pageCount` 可透传，分页器手写） | `paginationOptions` 接受完整 `PaginationOptions`，仅 Omit 掉 `onPaginationChange`；`manualPagination` / `rowCount` / `pageCount` 都在其中 — [Table.vue:205](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L205)、[RowPagination.ts:26–67](https://github.com/tanstack/table/blob/v8.21.3/packages/table-core/src/features/RowPagination.ts#L26-L67)；状态走 `pagination` v-model — [Table.vue:349](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L349) |
| 客户端分页 | **半原生**（需显式传 `getPaginationRowModel()`，分页器手写） | [table.md:602](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L602)：*"In this example, we use client-side pagination so we need to manually pass `getPaginationRowModel()`"* |
| 客户端排序 | **半原生**（排序状态与 `aria-sort` 原生；列头按钮手写） | "You can update a column `header` to render a [Button] … to toggle the sorting state" — [table.md:476](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L476)；仅 `enableSorting === true` 的列才输出 `aria-sort` — [Table.vue:626–629](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L626-L629) |
| 服务端排序 | **半原生**（`manualSorting` 透传 + `sorting` v-model；请求与列头交互手写） | `sortingOptions` Omit 掉 `getSortedRowModel` 但保留 `manualSorting` — [Table.vue:180](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L180)、[RowSorting.ts:215](https://github.com/tanstack/table/blob/v8.21.3/packages/table-core/src/features/RowSorting.ts#L215)；语义见 [Sorting guide](https://tanstack.com/table/v8/docs/guide/sorting)：*"When `manualSorting` is set to `true`, the table will assume that the data that you provide is already sorted"* |
| 行选择 API | **原生**（`rowSelection` v-model + TanStack selection API；复选框列与「全选」表头手写） | `rowSelection` v-model — [Table.vue:344](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L344)；示例在 `cell`/`header` 里自行 `h(UCheckbox, ...)` — [TableRowSelectionExample.vue](https://github.com/nuxt/ui/blob/v4.13.2/docs/app/components/content/examples/table/TableRowSelectionExample.vue)、[table.md:353–370](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L353-L370) |
| 树形行 | **原生**（`get-sub-rows` + `expanded` v-model） | *"You can use the `get-sub-rows` prop to display hierarchical (tree) data … set `:get-sub-rows="row => row.children"`"* — [table.md:725–728](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L725-L728)；`getSubRows` 在 `useForwardProps` 白名单内 — [Table.vue:354](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L354)；`ExpandedState` 支持 `true`（全展开）— [RowExpanding.ts:13](https://github.com/tanstack/table/blob/v8.21.3/packages/table-core/src/features/RowExpanding.ts#L13) |
| 列显隐 | **原生**（`column-visibility` v-model；切换菜单手写） | [Table.vue:340](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L340)；示例用 `UDropdownMenu` + `column.getCanHide()/toggleVisibility()` — [TableColumnVisibilityExample.vue](https://github.com/nuxt/ui/blob/v4.13.2/docs/app/components/content/examples/table/TableColumnVisibilityExample.vue)、[table.md:539–557](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L539-L557) |
| 空状态 | **原生**（`empty` prop + `#empty` slot） | `empty?: string` — [Table.vue:128](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L128)；模板 fallback `props.empty \|\| t('table.noData')` — [Table.vue:808–810](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L808-L810) |
| 加载态 | **原生**（`loading` + `#loading` slot；loading 时自动隐藏空状态） | [table.md:147](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L147)、[table.md:197](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L197)；`<slot name="loading" />` — [Table.vue:802](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L802) |
| 列宽 / `table-layout: fixed` | **手写**（无 `<colgroup>`，`size` 字段不落到 DOM） | 组件只用 `getColumnStyles()` 处理 pinning 的 `left/right`，不读 `column.getSize()` — [Table.vue:611–621](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L611-L621)。开放 issue：[#7399 `UTable: allow a <colgroup>`](https://github.com/nuxt/ui/issues/7399)，workaround 是 `ui.base: 'w-full table-fixed'` + `meta.class.th` |
| 列宽拖拽 | **不支持** | [issue #3761](https://github.com/nuxt/ui/issues/3761) 于 2025-12-22 因 inactivity 关闭；维护者 2025-05-09 回复 *"Not implemented as of now."* |
| 行双击事件 | **不支持**（只有 `@select` / `@hover` / `@contextmenu`） | [Table.vue:211–213](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L211-L213)；`Table.vue` 中 `dblclick` 出现次数为 0 |
| 行内单元格编辑 | **不支持** | 无 editing feature；`USwitch` / `UInput` 只能作为 `cell` 渲染内容自行接线 |
| 行预置 id（跨页保持选择） | **原生**（`getRowId` 透传） | `getRowId` 在转发白名单 — [Table.vue:354](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L354)；默认 id 是行序号 `${index}`，见 [table.ts:375–377](https://github.com/tanstack/table/blob/v8.21.3/packages/table-core/src/table.ts#L375-L377)；原始诉求 [issue #3255](https://github.com/nuxt/ui/issues/3255) |
| 分组行 / 行 pinning / 虚拟化 | **半原生**（全部靠 options 透传） | 分组需自备 `getGroupedRowModel` — [table.md:305–315](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L305-L315)；`rowPinningOptions` — [Table.vue:200](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L200)；`virtualize` — [table.md:681–686](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L681-L686) |

### 2.1 自定义单元格渲染

三种方式，全部是一等公民：

1. **`cell` / `header` 渲染函数**（推荐用于按钮、标签、开关这类组件）：
   > "To render components or other HTML elements, you need to use the Vue `h` function inside the `header` and `cell` props."
   > — [table.md:102](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L102)
2. **命名插槽**（推荐用于需要保留模板写法的复杂单元格）：
   > "Use the `#<column>-header` slot to customize the header of a column. … Use the `#<column>-cell` slot to customize the cell of a column. You will have access to the `cell`, `column`, `getValue`, `renderValue`, `row`, and `table` properties in the slot scope."
   > — [table.md:745–747](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L745-L747)；
   > 实现：`<slot :name="\`${cell.column.id}-cell\`" v-bind="cell.getContext()">` — [Table.vue:712](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L712)
3. **`expanded` 插槽**（展开行内容）— [Table.vue:726](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L726)

能放什么：任何 VNode。官方示例覆盖 `UBadge`、`UButton`、`UCheckbox`、`UDropdownMenu`、`UAvatar`
（[table.md:261–303](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L261-L303)）。
`USwitch` 同理，但要自己持有「切换中」状态并调 API——组件不提供任何编辑生命周期。

**关于旧实现 `getRenderKey` 强制重挂**：在 `UTable` 里不需要。`row.id` + `cell.id` 作为 `v-for` key，
`data` 更新走 `watch(() => props.data)` → 整体替换数组（[Table.vue:656–658](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L656-L658)），
渲染函数读取的是当次 `CellContext`，不存在「列对象引用不变导致不刷新」的问题。
**唯一要配的是 `getRowId`**：默认 id 为行序号，分页/排序/过滤后行序号会变，选择态和展开态就会串行。
接数据库时必须传 `:get-row-id="row => row.id"`（或等价物）。

## 3. `UForm` + Zod：条件 / 跨字段 / 异步 / 本地化

### 3.1 机制

- `UForm` 接受任何 **Standard Schema**（Zod / Valibot / Yup / Joi / Superstruct / Regle）或自定义 `validate` 函数：
  > "Use the Form component to validate form data using any validation library supporting [Standard Schema](https://github.com/standard-schema/standard-schema) such as Valibot, Zod, Regle, Yup, Joi or Superstruct or your own validation logic."
  > — [form.md:16](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/form.md?plain=1#L16)
  > ⚠️ "**No validation library is included** by default, ensure you **install the one you need**." — [form.md:28](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/form.md?plain=1#L28)
- 校验适配层只有十几行：读 `schema['~standard'].validate(state)`，把 `issues` 映射成 `{ name: path.join('.'), message }`：
  ```ts
  const result = await schema['~standard'].validate(state)
  if (result.issues) {
    return { errors: result.issues.map(issue => ({
      name: issue.path?.map(item => typeof item === 'object' ? item.key : item).join('.') || '',
      message: issue.message
    })), result: null }
  }
  ```
  — [utils/form.ts:20–40](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/utils/form.ts#L20-L40)
- 所以 **Zod 的 `.refine` / `.superRefine` 能力可以原样使用**，包括 `path: ['confirm']` 这种把错误挂到指定字段的能力：
  > ```ts
  > .refine((data) => data.password === data.confirm, {
  >   error: "Passwords don't match",
  >   path: ["confirm"],
  > })
  > ```
  > — [Zod: refine](https://zod.dev/api)
- 错误名匹配：`UFormField name="x"` 精确匹配；嵌套用点号；数组项带下标需 `error-pattern`：
  > "Nested fields are matched using dot notation. … Errors on array items include the index in their name (e.g. `tags.0`, `tags.1`) … Use the `error-pattern` prop with a regular expression"
  > — [form.md:106–109](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/form.md?plain=1#L106-L109)；
  > 实现见 [FormField.vue:84](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/FormField.vue#L84)

### 3.2 四类校验的可行性

| 需求 | 可行？ | 写法 | 依据 |
| --- | --- | --- | --- |
| 条件校验（A 字段有值才必填 B） | ✅ | `z.object({...}).superRefine((v, ctx) => { if (v.kind === 'x' && !v.b) ctx.addIssue({ path: ['b'], ... }) })`；或 `z.discriminatedUnion` | `superRefine` 可产出任意 issue — [Zod API](https://zod.dev/api)；`UForm` 只依赖 `~standard`，不限制 schema 形状 |
| 跨字段校验（两次密码一致） | ✅ | `.refine(fn, { path: [...] })` | [Zod API](https://zod.dev/api) |
| 异步校验（用户名查重） | ✅ | `schema.refine(async ...)`；`UForm` 用 `await schema['~standard'].validate(state)`，Zod 的 `~standard.validate` 本身会走 async 分支 | [Zod API: async refinement](https://zod.dev/api)；[utils/form.ts:24](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/utils/form.ts#L24)；Zod `standardProps` 在同步失败后回落到 `validateAsync` — [core/schemas.ts](https://github.com/colinhacks/zod/blob/main/packages/zod/src/v4/core/schemas.ts) |
| 错误信息本地化 | ✅（两条路） | ① `z.config(zhCN())` 全局错误映射；② 每个字段自带 message | Zod 内置 locale：*"To support internationalization of error message, Zod provides several built-in locales … `zhCN — Simplified Chinese`"* — [Zod error customization](https://zod.dev/error-customization)；`zod/locales` 导出 `zhCN` — [locales/index.ts:61](https://github.com/colinhacks/zod/blob/main/packages/zod/src/v4/locales/index.ts) |

补充：Nuxt UI 自身的 UI 文案（表格「没有数据」、分页、日期段）走 `UApp :locale`，内置 `zh_cn`：
`table.noData` 为「没有数据」— [locale/zh_cn.ts:228–230](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/locale/zh_cn.ts#L228-L230)；
接入方式见 [Vue i18n 集成](https://ui.nuxt.com/docs/getting-started/integrations/i18n/vue)。

### 3.3 与 Element Plus `FormItemRule` + `validate(cb)` 的差距

| 能力 | Element Plus | Nuxt UI `UForm` | 影响 |
| --- | --- | --- | --- |
| 整表校验 | `formEl.validate(cb)` | `form.validate()` → `Promise<T>`；失败抛 `FormValidationException` | ✅ 等价 |
| 单字段校验 | `formEl.validateField('x')` | **无**（`validate({ name: [...] })` 可定向校验，但不会自动聚焦） | 需手写聚焦逻辑 |
| 重置 | `resetFields()` / `setInitialValues()` | **无**（只有 `clear(path)` 清错误） | 需自行保存快照并赋值 |
| 滚动到错误字段 | `scrollToField()` / `scroll-into-view` | **无**（`@error` 事件给了 `id`，可自己 `document.getElementById`） | 需手写 |
| 按字段关闭触发 | `validate-event=false` | **无逐字段开关**；只有表单级 `validateOn` 与字段级 `eagerValidation` | 需把该字段放到不触发校验的容器里，或接受默认行为 |
| label 宽度 | `label-width` | **无**（`orientation="horizontal"` 用 flex，见 [theme/form-field.ts:30–32](https://github.com/nuxt/ui/blob/v4.13.2/src/theme/form-field.ts#L30-L32)） | 需 CSS 覆盖 |
| Rule 触发时机 | 每条 rule 可配 `trigger: 'blur' \| 'change'` | 全局 `validateOn: ['input','blur','change']`，按字段只分「立即 / 失焦后」 | 粒度更粗 |

Element Plus 侧依据：[Form 文档 · Form Exposes](https://element-plus.org/en-US/component/form.html)（`validate` / `validateField` /
`resetFields` / `scrollToField` / `clearValidate` / `FormItemRule.trigger`）。
Nuxt UI 侧依据：[Form.vue:421–496](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Form.vue#L421-L496)（暴露的 `api` 对象只有
`validate / errors / setErrors / submit / getErrors / clear / disabled / loading / dirty / dirtyFields / blurredFields / touchedFields`）；
`resetFields`、`scrollToField` 在 `Form.vue` 中出现次数为 **0**。

### 3.4 表单值适配

这是**原 `xaInput` 24 种输入类型里最难自动化的部分**，因为每个 Nuxt UI 组件的 `v-model` 契约不同：

| 旧 `type` | 新组件 | 值形态差异 |
| --- | --- | --- |
| `datetime` / `date` / `year` | `UInputDate` + `UCalendar` | 值是 `DateValue`（`@internationalized/date` 的 `CalendarDate`），不是字符串 — [input-date.md:25](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/input-date.md?plain=1#L25)、[calendar.md](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/calendar.md)。年份选择用 `UCalendar type="year"` |
| `time` | `UInputTime` | 值是 `TimeValue`（`[12, 30, 0]` 形态）— [input-time.md:28–34](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/input-time.md?plain=1#L28-L34) |
| `select` / `selects` | `USelect` / `USelectMenu` | 默认 `value-key: 'value'`；需要 id 映射时显式传 `value-key` — [Select.vue:92](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Select.vue#L92)；`SelectMenu` 默认吃整个对象，配 `by` 比较 — [select-menu.md:114–180](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/select-menu.md?plain=1#L114-L180) |
| `remoteSelect` | `USelectMenu` / `UInputMenu` | 无 `remoteMethod` prop；需 `ignore-filter` + `v-model:search-term` 自接请求 — [input-menu.md:845–926](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/input-menu.md?plain=1#L845-L926) |
| `switch` | `USwitch` | 无 `activeValue/inactiveValue`，但支持 `true-value` / `false-value` — [Switch.vue:12](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Switch.vue#L12) |
| `image` / `files` | `UFileUpload` | 值是原生 `File` 或 `FileUploadItem`，**组件不做上传**（无 `action` prop，只透传原生 `formaction`）— [FileUpload.vue:22](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/FileUpload.vue#L22)；上传进度需自定义 item + slots — [file-upload.md:301–312](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/file-upload.md?plain=1#L301-L312) |
| `checkbox` | `UCheckboxGroup` | `items` 数组 + `value-key` |
| `radio` | `URadioGroup` | `items` 数组 |
| `editor` | `UEditor` | TipTap，支持 JSON / HTML / Markdown — [editor.md](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/editor.md) |
| `color` | `UColorPicker` | 字符串，`format` 可选 `rgb/hsl/...` — [color-picker.md](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/color-picker.md) |
| `icon` | `UInputMenu` + 图标列表，或自建 | 无专用 icon picker |
| `city` | 无 | 需外部行政区划数据 |

**结论**：24 种输入类型不存在「一个字符串映射表」的等价物。每个字段要写 `<UFormField><UInput v-model="..."/></UFormField>`，
日期、文件、远程多选三类必须加适配（`toModel` / `fromModel`）。这部分**按页面手写是可接受的**，但要提前定一个
「日期一律存字符串」之类的约定，否则每个页面都会踩一遍。

## 4. 付费 Pro 依赖：已核查，红线通过

- v4 合并公告：
  > "Nuxt UI v4 marks a major milestone: **Nuxt UI and Nuxt UI Pro are now unified into a single, fully open-source and free library**. You now have access to 125+ production-ready components, all available in the `@nuxt/ui` package."
  > — [migration.md:8](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/1.getting-started/3.migration.md?plain=1#L8)
- FAQ：
  > "**Is Nuxt UI free to use?** Yes! Nuxt UI is completely free and open source under the MIT license. All 125+ components are available to everyone."
  > — [index.md:145–146](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/1.getting-started/1.index.md?plain=1#L145-L146)
- LICENSE 为 MIT — [LICENSE.md](https://github.com/nuxt/ui/blob/v4.13.2/LICENSE.md)
- `@nuxt/ui-pro` 在 npm 上已被弃用：
  > `deprecated: "@nuxt/ui-pro is now part of @nuxt/ui. See https://ui.nuxt.com/docs/getting-started/migration"`
  > — npm registry `@nuxt/ui-pro`，latest 停在 `3.3.7`（2025-10-23）
- 历史核查：v3 时代 `@nuxt/ui`（免费）的 `src/runtime/components` 已包含 `Table.vue` / `Form.vue` / `FormField.vue` /
  `FileUpload.vue` / `ColorPicker.vue` 等；`docs/content/3.components/table.md` 也在免费文档树内。
  也就是说 **`UTable` 从来不是 Pro 组件**。
- 依赖面：`@nuxt/ui@4.13.2` 自带 `@tanstack/vue-table` 与 `@tanstack/vue-virtual`；peer 只要求 `vue@^3.5.0` /
  `tailwindcss@^4` / `zod@^3.24 || ^4`（Zod 为 optional peer，不装则自己传 `validate`）— [package.json](https://github.com/nuxt/ui/blob/v4.13.2/package.json)

**唯一需要留意的「隐性成本」**：Nuxt UI v4 强依赖 **Tailwind CSS v4**（peer `tailwindcss: ^4`）。
这是技术选型问题，不是付费问题。

## 5. `UTable` 不够时：社区通行做法与代价

> 按新的问法，这里只列方案与代价，**不给封装建议**。

`UTable` 基于 TanStack Table v8，所以「`UTable` 不够」时，实际不是换库，而是**绕过 `UTable` 的渲染层，直接用 TanStack 实例**：

| 缺的能力 | 社区 / 官方做法 | 代价 |
| --- | --- | --- |
| 固定列宽 / `table-layout: fixed` | `ui.base: 'w-full table-fixed'` + 每列 `meta.class.th` 给宽度；等 [#7399](https://github.com/nuxt/ui/issues/7399) 落地 | 低。每页抄一行 `ui` 配置 |
| 列宽拖拽 | 自建 `<colgroup>`，或换 DataGrid 库（AG Grid 等） | 中。`columnSizingOptions` 只给状态不给 UI，没有官方方案 |
| 行双击编辑 | 在 `UTable` 根元素上做事件委托（`$attrs` 落在 root `<div>`，见 [Table.vue:854](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L854)），配合 `@select` 拿 row；或在某个 cell 内自带双击区域 | 低–中。委托时要排除按钮/输入等交互元素（`onRowSelect` 已有同类判断：`target.closest('a, button, input, label, select, textarea')` — [Table.vue:563–575](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Table.vue#L563-L575)） |
| 完全自定义表格 DOM | 用 `useVueTable`（`@tanstack/vue-table`，MIT）+ 自己写 `<table>` | 中–高。等于重写 `UTable` 的 850 行渲染与主题 |
| 树形大表 / 万行 | `virtualize`（原生）+ `get-sub-rows`；外部滚动容器用 `virtualize.getScrollElement`（4.10+） | 低。注意 *"Row pinning is not supported when virtualization is enabled."* — [table.md:686](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/table.md?plain=1#L686) |
| 日历 / 日期范围 | `UCalendar`（含 `type="year"` / `type="month"` / `range`）；`UInputDate` 只提供字段，弹层需自己配 `UPopover` + `UCalendar` | 低。**不需要 VCalendar** |

`UCalendar` 的 year/month/range 三种模式见 [calendar.md:65–142](https://github.com/nuxt/ui/blob/v4.13.2/docs/content/docs/2.components/calendar.md?plain=1#L65-L142)；
`UInputDate` 本身只是日期字段（`DateFieldRoot`），官方示例要自己拼 `UPopover` + `UCalendar` — [InputDateDatePickerExample.vue](https://github.com/nuxt/ui/blob/v4.13.2/docs/app/components/content/examples/input-date/InputDateDatePickerExample.vue)。

## 6. 哪些原 `xaTable` 能力必须每页手写

这是决策票 [#43](https://github.com/Xingwd/xadmin/issues/43) 需要的输入。左列是旧 `xaTable` 免费提供的能力，右列是原生栈里的现状。

| 旧能力（`xaTable.ts` / `components/table`） | 原生栈现状 | 必须每页手写？ | 备注 |
| --- | --- | --- | --- |
| 声明 `column` 数组 → 渲染表格 | `UTable :columns` 原生 | ❌ | schema 是 TanStack `ColumnDef`，不是 Element prop 名；旧 `formatter(row, column, value, index)` 对应 `cell: ({ row }) => ...` |
| `render: 'tags' \| 'tag' \| 'datetime' \| 'buttons' \| ...` 13 种渲染器 | `cell` 渲染函数 / `#<key>-cell` 插槽 | ✅（每个用到的单元格类型写一次） | 可在模块内写局部小函数，不算「造框架」 |
| `getRenderKey` 强制重挂 | 不需要 | ❌ | `UTable` 的 `v-for` key 是 `row.id` + `cell.id` |
| 查询（`index()`）+ `before` / `after` 钩子 | TanStack Query / `useFetch` 自接 | ✅ | 组件没有任何内置数据获取；`UTable` 只接 `data` 数组 |
| 通用搜索 `operator`（14 种：`eq/LIKE/RANGE/NULL/...`）→ 后端 `commonSearch` JSON | 无 | ✅（整页最重的一块） | 后端契约见 `app/models/query.py` 的 `CommonSearchParam` 与 `app/api/deps.py:119` 的 `build_common_search_params`；前端要自己把 14 种 operator 映射成输入控件 |
| `propType` 字符串/数字/布尔 coercion | Zod `z.coerce` 或手写 | 半 ✅ | [Zod: Coercion](https://zod.dev/api) |
| 快速搜索 `quickSearch` | `globalFilter` 状态 + `UInput` | ✅ | `globalFilter` 是客户端过滤；服务端需自己绑 `v-model:global-filter` 并 watch |
| 分页器（`el-pagination` + `pageSizes`） | `UPagination` 自拼 | ✅ | `UTable` 不渲染分页器；`UPagination` 的 `total` 是「总条数」语义 — [Pagination.vue:12](https://github.com/nuxt/ui/blob/v4.13.2/src/runtime/components/Pagination.vue#L12) |
| 服务端分页接线（`skip` / `limit` ↔ `pageIndex` / `pageSize`） | manualPagination + 自写 watch | ✅ | 后端 `PaginationParams.skip` 是**页码**（1-based）、`limit` 是每页条数 — [`app/models/query.py`](https://github.com/Xingwd/xadmin/blob/develop/backend/app/models/query.py)；TanStack 是 `pageIndex`（0-based）/ `pageSize`，要转换 |
| 服务端排序接线（`orderBy` / `orderDirection`） | manualSorting + 自写 watch | ✅ | TanStack `sorting` 是 `SortingState` 数组，后端只接受单个 `order_by` / `order_direction` |
| `columnDisplay` 列显隐开关 + 持久化 | `v-model:column-visibility` 原生；菜单与持久化手写 | 半 ✅ | 菜单约 20 行（见官方示例） |
| 行选择 + 全选/取消 + 子级联动 | `v-model:row-selection` 原生；`UCheckbox` 列手写 | 半 ✅ | TanStack 的 `enableSubRowSelection` 默认 `true`，`toggleSelected` 会递归子行 — [RowSelection.ts:485–492](https://github.com/tanstack/table/blob/v8.21.3/packages/table-core/src/features/RowSelection.ts#L485-L492)、[RowSelection.ts:547–577](https://github.com/tanstack/table/blob/v8.21.3/packages/table-core/src/features/RowSelection.ts#L547-L577) |
| 树形表格 + 展开/折叠全部 | `get-sub-rows` + `expanded` 原生 | 半 ✅ | 全展开 = `:expanded="true"`（`ExpandedState` 支持布尔 `true`）— [RowExpanding.ts:13](https://github.com/tanstack/table/blob/v8.21.3/packages/table-core/src/features/RowExpanding.ts#L13) |
| 双击行进入编辑 | 无 | ✅ | root `$attrs` + 事件委托 |
| 表单弹窗开合 / `toggleForm('Add'\|'Edit')` / 批量编辑逐行提交 | `UModal` + 自写状态机 | ✅ | `UForm` 只管校验与提交，不管开关与「保存并编辑下一条」 |
| `defaultItems` 重置 | 自存快照 | ✅ | `UForm` 无 `resetFields` |
| 权限门控 `auth('add'\|'edit'\|'del')` | `v-permission` / `usePermission()` 自接 | ✅ | 取决于权限票 [#33](https://github.com/Xingwd/xadmin/issues/33)；`UTable` 不管 |
| 行内 switch 即时保存 + 失败回滚 | 无 | ✅ | 要自己维护 `loading` 与乐观更新 |
| 通用搜索 URL 同步（`acceptQuery` / route query） | 无 | ✅ | `useRoute()` / `useRouter()` 自写 |
| 错误提示（`notifyRequestError`） | `useToast()` | 半 ✅ | 可接受；但这是应用级，不是表格级 |

### 6.1 汇总：手写量估计

按旧用户管理页（`index.vue` 197 行 + `popupForm.vue` 176 行，复用 `table/index.vue` 243 行、`header/index.vue` 253 行、
`commonSearch/index.vue` 230 行、`formItem/index.vue` 163 行、`xaInput/index.vue` 404 行、`xaTable.ts` 609 行）的等价功能：

| 层 | 旧代码（一次性 + 每页） | 原生栈每页手写 |
| --- | --- | --- |
| 表格渲染 | `components/table/index.vue` 243 行（一次性） | ~40–80 行（columns 定义 + 渲染函数） |
| 工具栏 / 快速搜索 / 列显隐 | `header/index.vue` 253 行 + `commonSearch/index.vue` 230 行（一次性） | ~60–120 行/页 |
| 通用搜索 operator → 后端参数 | `xaTable.ts` 中 `initCommonSearch` / `getCommonSearchData` / `setCommonSearchData`（约 150 行，一次性） | ~80–150 行/页（若每个模块都支持 14 种 operator） |
| 分页 / 排序接线 | `xaTable.ts` 中 `onTableAction` 等（约 60 行，一次性） | ~30–50 行/页 |
| 表单 | `xaInput` 404 行 + `formItem` 163 行（一次性） | ~100–200 行/页（取决于字段数） |
| 增删改 mutation + 提交 | `xaTable.ts` 中 `onSubmit` / `del`（约 120 行，一次性） | ~40–80 行/页 |

**判断**：放弃 `xaTable` 后，单个模块从「声明约 90 行列定义」变成「200–500 行页面代码」。
这是项目方已明确接受的代价（页面之间允许重复）。**但「通用搜索 operator 映射」是唯一的真实规模风险**：
它同时牵连后端契约（`CommonSearchParam`）、14 种控件、URL 同步三处，逐页复制的成本最高。

## 7. 对决策票 #43 的直接回答

> 以下为研究结论，不是封装建议。

1. **抽象覆盖到哪一层？** 原生栈里「数据层」（查询 / 分页 / 排序 / 选择）已经是 TanStack 的职责，「视图层」
   （工具栏 / 弹窗 / 表单开合）完全空白。若未来仍要抽象，边界应画在**后端契约适配**这一层
   （`skip/limit/order_by/common_search` ↔ TanStack state），而不是表格 UI 本身——UI 已由 `UTable` 承担。
2. **列定义 schema 形状？** 直接跟 `ColumnDef` 走。任何自定义一层再适配，都会重新引入旧
   `v-bind="item"` 那种「prop 名与组件不一致」的问题。
3. **单元格自定义渲染？** 用 `cell` 渲染函数或 `#<key>-cell` 插槽。旧的 `import.meta.glob` 注册表 +
   `getRenderKey` 不需要复刻，`UTable` 的 key 机制已经正确。
4. **权限门控挂在哪？** `UTable` 不参与，由 `v-permission` 指令处理（等 #33）。
5. **第一个试验田？** 用户管理可行，但建议**先做「只读列表 + 分页 + 排序」**，再补通用搜索，最后补表单弹窗；
   一次性把 14 种 operator 全做会掩盖真实工作量。

## 附：核查方法与版本

- Nuxt UI 源码：`nuxt/ui` tag `v4.13.2`，GitHub Contents API 逐文件拉取后本地 `grep -n` 定位行号。
- TanStack Table 源码：`TanStack/table` tag `v8.21.3`，`packages/table-core/src/features/*`。
- Nuxt UI 文档：线上 `https://ui.nuxt.com/components/table`、`/components/form`、`/components/form-field`，
  并与 tag `v4.13.2` 的 `docs/content/docs/2.components/*.md` 内容逐条核对。
- Zod 文档：`https://zod.dev/api`、`https://zod.dev/error-customization`；Zod 源码：`colinhacks/zod` `main`
  的 `packages/zod/src/v4/core/schemas.ts`（`standardProps`）。
- npm registry：`@nuxt/ui`（4.13.2, MIT）、`@nuxt/ui-pro`（deprecated, latest 3.3.7）、`@tanstack/vue-table`（9.3.1, MIT）。
- Element Plus 对照：`https://element-plus.org/en-US/component/form.html`（Form Exposes / FormItemRule）。
