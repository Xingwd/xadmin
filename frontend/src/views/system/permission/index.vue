<template>
    <div class="default-main xa-table-box">
        <TableHeader
            :buttons="['refresh', 'add', 'edit', 'delete', 'quickSearch', 'columnDisplay']"
            :quick-search-placeholder="t('Quick search placeholder', { fields: t('system.permissions.Title') + '/' + t('system.permissions.Code') })"
        />
        <Table :pagination="false" />
        <PopupForm />
    </div>
</template>

<script setup lang="ts">
import { provide } from 'vue'
import PopupForm from './popupForm.vue'
import Table from '/@/components/table/index.vue'
import TableHeader from '/@/components/table/header/index.vue'
import { defaultOptButtons } from '/@/components/table'
import { useI18n } from 'vue-i18n'
import XaTableClass from '/@/utils/xaTable'
import { PermissionsService } from '/@/client'

defineOptions({
    name: 'system/permission',
})

const { t } = useI18n()
const optButtons = defaultOptButtons(['edit', 'delete'])
// 系统权限可编辑展示属性，但不可删除；自定义权限两者皆可
const deleteButton = optButtons.find((btn) => btn.name === 'delete')
if (deleteButton) {
    deleteButton.display = (row) => row.origin === 'custom'
}

const xaTable = new XaTableClass(
    {
        queryKey: 'permissions',
        index: PermissionsService.readPermissions,
        add: PermissionsService.createPermission,
        edit: PermissionsService.updatePermission,
        del: PermissionsService.deletePermission,
    },
    {
        pagination: false,
        permissions: {
            index: 'system:permission:read',
            add: 'system:permission:create',
            edit: 'system:permission:update',
            del: 'system:permission:delete',
        },
        column: [
            { type: 'selection', align: 'center' },
            { label: t('system.permissions.Code'), prop: 'code', align: 'left', width: '260', showOverflowTooltip: true },
            { label: t('system.permissions.Title'), prop: 'title', align: 'left', width: '180' },
            {
                label: t('system.permissions.Origin'),
                prop: 'origin',
                align: 'center',
                width: '110',
                render: 'tag',
                custom: { system: 'info', custom: 'success' },
                replaceValue: { system: t('system.permissions.origin system'), custom: t('system.permissions.origin custom') },
            },
            {
                label: t('system.permissions.Menu group'),
                prop: 'menu_title',
                align: 'center',
                width: '140',
                formatter: (_row, _column, cellValue) => cellValue ?? t('system.permissions.Ungrouped'),
            },
            {
                label: t('State'),
                prop: 'is_active',
                align: 'center',
                width: '90',
                render: 'tag',
                custom: { false: 'warning', true: 'success' },
                replaceValue: { false: t('Disable'), true: t('Enable') },
            },
            { label: t('Update time'), prop: 'updated_at', align: 'center', width: '160', render: 'datetime' },
            { label: t('Create time'), prop: 'created_at', align: 'center', width: '160', render: 'datetime' },
            { label: t('Operate'), align: 'center', width: '130', render: 'buttons', buttons: optButtons },
        ],
    },
    {
        defaultItems: {
            title: '',
            description: '',
            menu_id: null,
        },
    }
)

provide('xaTable', xaTable)
xaTable.mount()
</script>
