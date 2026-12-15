<template>
    <div class="default-main xa-table-box">
        <el-alert class="xa-table-alert" v-if="xaTable.table.remark" :title="xaTable.table.remark" type="info" show-icon />

        <TableHeader
            :buttons="['refresh', 'add', 'edit', 'delete', 'unfold', 'quickSearch', 'columnDisplay']"
            :quick-search-placeholder="t('Quick search placeholder', { fields: t('system.menus.Title') })"
        />
        <Table ref="tableRef" :pagination="false" />

        <PopupForm />
    </div>
</template>

<script setup lang="ts">
import { ref, onMounted, provide } from 'vue'
import PopupForm from './popupForm.vue'
import Table from '/@/components/table/index.vue'
import TableHeader from '/@/components/table/header/index.vue'
import { defaultOptButtons } from '/@/components/table'
import { useI18n } from 'vue-i18n'
import XaTableClass from '/@/utils/xaTable'
import { MenusService } from '/@/client'

defineOptions({
    name: 'system/menu',
})

const { t } = useI18n()
const tableRef = ref()
const xaTable = new XaTableClass(
    {
        queryKey: 'menus',
        index: MenusService.readMenus,
        add: MenusService.createMenu,
        edit: MenusService.updateMenu,
        del: MenusService.deleteMenu,
    },
    {
        pagination: false,
        permissions: {
            index: 'system:menu:read',
            add: 'system:menu:create',
            edit: 'system:menu:update',
            del: 'system:menu:delete',
        },
        expandAll: false,
        dblClickNotEditColumn: [undefined, 'cache', 'status'],
        column: [
            { type: 'selection', align: 'center' },
            { label: t('system.menus.Title'), prop: 'title', align: 'left', width: '200' },
            { label: t('system.menus.Code'), prop: 'code', align: 'left', width: '180', showOverflowTooltip: true },
            { label: t('utils.Icon'), prop: 'icon', align: 'center', width: '60', render: 'icon', default: 'fa fa-circle-o' },
            {
                label: t('system.menus.Item type'),
                prop: 'menu_item_type',
                align: 'center',
                render: 'tag',
                // 目录的 menu_item_type 为 null，用 default 回退为 dir 展示
                default: 'dir',
                custom: { dir: 'info', tab: 'primary', iframe: 'success', link: 'warning' },
                replaceValue: {
                    dir: t('system.menus.type dir'),
                    tab: t('system.menus.type tab'),
                    iframe: t('system.menus.type iframe'),
                    link: t('system.menus.type link'),
                },
            },
            { label: t('system.menus.Path'), prop: 'path', align: 'left', showOverflowTooltip: true },
            { label: t('Weight'), prop: 'weight', align: 'center', width: '100' },
            { label: t('Cache'), prop: 'cache', align: 'center', width: '80', render: 'switch' },
            {
                label: t('State'),
                prop: 'status',
                align: 'center',
                width: '80',
                render: 'tag',
                custom: { false: 'warning', true: 'primary' },
                replaceValue: { false: t('Disable'), true: t('Enable') },
            },
            { label: t('Update time'), prop: 'updated_at', align: 'center', width: '160', render: 'datetime' },
            { label: t('Create time'), prop: 'created_at', align: 'center', width: '160', render: 'datetime' },
            {
                label: t('Operate'),
                align: 'center',
                width: '130',
                render: 'buttons',
                buttons: defaultOptButtons(['edit', 'delete']),
            },
        ],
    },
    {
        defaultItems: {
            menu_item_type: 'dir',
            cache: false,
            status: true,
            weight: 0,
            icon: 'fa fa-circle-o',
        },
    },
    {
        index: () => {
            xaTable.table.expandAll = xaTable.table.query?.quickSearch ? true : false
        },
        onTableDblclick: (): boolean => {
            return xaTable.auth('edit')
        },
        onSubmit: () => {
            const items = xaTable.form.items!
            // 目录没有 menu_item_type，表单用 dir 占位后再提交为 null
            if (items.menu_item_type === 'dir') {
                items.menu_item_type = null
            }
            // 表单组件统一以字符串回传，提交前恢复类型
            items.weight = items.weight === '' || items.weight == null ? 0 : Number(items.weight)
            items.cache = items.cache === true || items.cache === 'true'
            items.status = items.status === true || items.status === 'true'
            return true
        },
    },
    {
        toggleForm: ({ operate }) => {
            if (operate == 'Add') {
                xaTable.form.items!.menu_item_type = 'dir'
            }
        },
        requestEdit: () => {
            if (!xaTable.form.items!.menu_item_type) {
                xaTable.form.items!.menu_item_type = 'dir'
            }
        },
    }
)

provide('xaTable', xaTable)

xaTable.mount()

onMounted(() => {
    xaTable.table.ref = tableRef.value
})
</script>
