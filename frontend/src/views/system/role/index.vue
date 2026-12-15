<template>
    <div class="default-main xa-table-box">
        <!-- 表格顶部菜单 -->
        <TableHeader
            :buttons="['refresh', 'add', 'edit', 'delete', 'quickSearch', 'columnDisplay']"
            :quick-search-placeholder="t('Quick search placeholder', { fields: t('system.roles.Role name') })"
        />

        <!-- 表格 -->
        <!-- 要使用`el-table`组件原有的属性，直接加在Table标签上即可 -->
        <Table />

        <!-- 表单 -->
        <PopupForm ref="formRef" />
    </div>
</template>

<script setup lang="ts">
import { cloneDeep } from 'lodash-es'
import { provide, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import PopupForm from './popupForm.vue'
import { defaultOptButtons } from '/@/components/table'
import TableHeader from '/@/components/table/header/index.vue'
import Table from '/@/components/table/index.vue'
import XaTableClass from '/@/utils/xaTable'
import { RolesService } from '/@/client'

defineOptions({
    name: 'system/role',
})

const formRef = ref()
const { t } = useI18n()
let optButtons: OptButton[] = [
    {
        render: 'tipButton',
        name: 'info',
        title: 'Info',
        text: '',
        type: 'info',
        icon: 'fa fa-search-plus',
        class: 'table-row-info',
        disabledTip: false,
        click: (row: TableRow) => {
            infoButtonClick(row)
        },
    },
]
optButtons = optButtons.concat(defaultOptButtons(['edit', 'delete']))

const xaTable = new XaTableClass(
    {
        queryKey: 'roles',
        index: RolesService.readRoles,
        add: saveRole,
        edit: saveRole,
        del: RolesService.deleteRole,
    },
    {
        column: [
            { type: 'selection', align: 'center' },
            { label: t('system.roles.Role name'), prop: 'name', align: 'left', width: '200' },
            { label: t('system.roles.Role code'), prop: 'code', align: 'left', width: '160' },
            {
                label: t('State'),
                prop: 'status',
                align: 'center',
                width: '90',
                render: 'tag',
                custom: { enabled: 'success', disabled: 'warning' },
                replaceValue: { enabled: t('Enable'), disabled: t('Disable') },
            },
            {
                label: t('system.roles.Permissions'),
                prop: 'permissions',
                align: 'center',
                formatter: (_row, _column, cellValue, _index) => {
                    return Array.isArray(cellValue) && cellValue.length > 0 ? (cellValue[0]?.title || '未知') + '等 ' + cellValue.length + ' 项' : ''
                },
            },
            {
                label: t('system.roles.Users'),
                prop: 'users',
                align: 'center',
                formatter: (_row, _column, cellValue, _index) => {
                    return Array.isArray(cellValue) && cellValue.length > 0 ? '共 ' + cellValue.length + ' 个' : ''
                },
            },
            { label: t('Update time'), prop: 'updated_at', align: 'center', width: '160', render: 'datetime' },
            { label: t('Create time'), prop: 'created_at', align: 'center', width: '160', render: 'datetime' },
            { label: t('Operate'), align: 'center', width: '130', render: 'buttons', buttons: optButtons },
        ],
        permissions: {
            index: 'system:role:read',
            add: 'system:role:create',
            edit: 'system:role:update',
            del: 'system:role:delete',
        },
    },
    {
        defaultItems: {
            status: 'enabled',
            sort: 0,
        },
    },
    {
        onTableDblclick: ({ row }) => {
            infoButtonClick(row)
            return false
        },
        // 提交前
        onSubmit: () => {
            const items = xaTable.form.items!
            items.sort = items.sort === '' || items.sort == null ? 0 : Number(items.sort)
            // 权限目录未加载成功时传 null，保存属性但不覆盖已有授权
            xaTable.form.extend!.permissionIds = formRef.value.isPermissionTreeReady() ? formRef.value.getCheckedPermissionIds() : null
            return true
        },
    },
    {
        // 切换表单后
        toggleForm({ operate }) {
            if (operate == 'Add') {
                xaTable.form.items!.permissions = []
            }
            formRef.value?.resetTree()
        },
        // 编辑请求完成后
        requestEdit: () => {
            formRef.value?.resetTree()
        },
    }
)

/** 点击查看详情按钮响应 */
const infoButtonClick = (row: TableRow) => {
    if (!row) return
    // 数据来自表格数据,未重新请求api,深克隆,不然可能会影响表格
    let rowClone = cloneDeep(row)
    xaTable.form.extend!.info = rowClone
    xaTable.form.operate = 'Info'
}

/**
 * 保存角色属性，再单独替换权限集合
 */
async function saveRole(payload: anyObj) {
    const items = payload.requestBody ?? payload
    const permissionIds: number[] | null = xaTable.form.extend!.permissionIds ?? null
    const roleData = {
        name: items.name,
        code: items.code,
        description: items.description,
        status: items.status,
        sort: items.sort,
    }
    const role =
        xaTable.form.operate == 'Add'
            ? await RolesService.createRole({ requestBody: roleData as any })
            : await RolesService.updateRole({ id: requestBody.id, requestBody: roleData as any })
    if (permissionIds !== null) {
        await RolesService.replaceRolePermissions({ id: role.id, requestBody: { permission_ids: permissionIds } })
    }
    return { message: 'Role saved successfully' }
}

provide('xaTable', xaTable)

xaTable.mount()
</script>

<style scoped lang="scss"></style>
