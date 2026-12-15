<template>
    <el-dialog
        class="xa-operate-dialog"
        :close-on-click-modal="false"
        :model-value="['Add', 'Edit'].includes(xaTable.form.operate!)"
        @close="xaTable.toggleForm"
        :destroy-on-close="true"
    >
        <template #header>
            <div class="title" v-drag="['.xa-operate-dialog', '.el-dialog__header']" v-zoom="'.xa-operate-dialog'">
                {{ xaTable.form.operate ? t(xaTable.form.operate) : '' }}
            </div>
        </template>
        <el-scrollbar v-loading="xaTable.form.loading" class="xa-table-form-scrollbar">
            <div
                class="xa-operate-form"
                :class="'xa-' + xaTable.form.operate + '-form'"
                :style="config.layout.shrink ? '' : 'width: calc(100% - ' + xaTable.form.labelWidth! / 2 + 'px)'"
            >
                <el-form
                    ref="formRef"
                    @keyup.enter="xaTable.onSubmit(formRef)"
                    :model="xaTable.form.items"
                    :label-position="config.layout.shrink ? 'top' : 'right'"
                    :label-width="xaTable.form.labelWidth + 'px'"
                    :rules="rules"
                    v-if="!xaTable.form.loading"
                >
                    <el-form-item prop="name" :label="t('system.roles.Role name')">
                        <el-input v-model="xaTable.form.items!.name"></el-input>
                    </el-form-item>
                    <el-form-item prop="code" :label="t('system.roles.Role code')">
                        <el-input v-model="xaTable.form.items!.code"></el-input>
                    </el-form-item>
                    <el-form-item :label="t('system.roles.Description')">
                        <el-input v-model="xaTable.form.items!.description" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }"></el-input>
                    </el-form-item>
                    <FormItem
                        :label="t('State')"
                        v-model="xaTable.form.items!.status"
                        type="radio"
                        :input-attr="{ border: true, content: { enabled: t('Enable'), disabled: t('Disable') } }"
                    />
                    <el-form-item :label="t('system.roles.Sort')">
                        <el-input v-model="xaTable.form.items!.sort" type="number"></el-input>
                    </el-form-item>
                    <el-form-item :label="t('system.roles.Permissions')">
                        <el-tree
                            ref="treeRef"
                            :key="xaTable.form.extend!.treeKey"
                            :default-checked-keys="xaTable.form.extend!.defaultCheckedKeys"
                            :default-expand-all="true"
                            show-checkbox
                            node-key="id"
                            :props="{ children: 'children', label: 'label' }"
                            :data="permissionTree"
                            class="w100"
                        />
                    </el-form-item>
                </el-form>
            </div>
        </el-scrollbar>
        <template #footer>
            <div :style="'width: calc(100% - ' + xaTable.form.labelWidth! / 1.8 + 'px)'">
                <el-button @click="xaTable.toggleForm('')">{{ t('Cancel') }}</el-button>
                <el-button v-blur :loading="xaTable.form.submitLoading" @click="xaTable.onSubmit(formRef)" type="primary">
                    {{ t('Save') }}
                </el-button>
            </div>
        </template>
    </el-dialog>
    <!-- 查看详情 -->
    <el-dialog class="xa-operate-dialog" :model-value="xaTable.form.operate === 'Info'" @close="xaTable.toggleForm" :destroy-on-close="true">
        <template #header>
            <div class="title" v-drag="['.xa-operate-dialog', '.el-dialog__header']" v-zoom="'.xa-operate-dialog'">{{ t('Info') }}</div>
        </template>
        <el-scrollbar class="xa-table-form-scrollbar">
            <div class="xa-operate-form">
                <el-descriptions :title="t('Basic information')" :column="2" border>
                    <el-descriptions-item :label="t('Id')">{{ xaTable.form.extend!.info.id }}</el-descriptions-item>
                    <el-descriptions-item :label="t('system.roles.Role name')">{{ xaTable.form.extend!.info.name }}</el-descriptions-item>
                    <el-descriptions-item :label="t('system.roles.Role code')">{{ xaTable.form.extend!.info.code }}</el-descriptions-item>
                    <el-descriptions-item :label="t('State')">{{ xaTable.form.extend!.info.status }}</el-descriptions-item>
                </el-descriptions>
                <el-descriptions :title="t('system.roles.Permission list')" :column="2" border style="margin-top: 20px" />
                <el-table :data="xaTable.form.extend!.info.permissions" style="width: 100%">
                    <el-table-column prop="code" :label="t('system.permissions.Code')" />
                    <el-table-column prop="title" :label="t('system.permissions.Title')" />
                </el-table>
            </div>
        </el-scrollbar>
    </el-dialog>
</template>

<script setup lang="ts">
import { reactive, ref, inject, computed } from 'vue'
import { useI18n } from 'vue-i18n'
import type XaTableClass from '/@/utils/xaTable'
import type { FormInstance, ElTree, FormItemRule } from 'element-plus'
import FormItem from '/@/components/formItem/index.vue'
import { buildValidatorData } from '/@/utils/validate'
import { uuid } from '/@/utils/random'
import { useConfig } from '/@/stores/config'
import { PermissionsService } from '/@/client'
import { useQuery } from '@pinia/colada'

const config = useConfig()
const formRef = ref<FormInstance>()
const treeRef = ref<InstanceType<typeof ElTree>>()
const xaTable = inject('xaTable') as XaTableClass

const { t } = useI18n()

const rules: Partial<Record<string, FormItemRule[]>> = reactive({
    name: [buildValidatorData({ name: 'required', title: t('system.roles.Role name') })],
    code: [buildValidatorData({ name: 'required', title: t('system.roles.Role code') })],
})

const { data: permissionsData } = useQuery({
    key: ['permissions', 'catalog'],
    query: () => PermissionsService.readPermissionOptions(),
    placeholderData: (previousData) => previousData,
})

const permissionTree = computed(() => {
    const groups = new Map<string, anyObj>()
    for (const permission of permissionsData.value ?? []) {
        const groupTitle = permission.menu_title || t('system.permissions.Ungrouped')
        if (!groups.has(groupTitle)) {
            groups.set(groupTitle, { id: `group:${groupTitle}`, label: groupTitle, children: [] })
        }
        groups.get(groupTitle)!.children.push({ id: permission.id, label: permission.title })
    }
    return Array.from(groups.values())
})

const getCheckedPermissionIds = (): number[] => {
    if (!treeRef.value) return []
    return treeRef.value.getCheckedKeys().filter((key): key is number => typeof key === 'number')
}

const resetTree = () => {
    const checked = (xaTable.form.items!.permissions ?? []).map((item: anyObj) => item.id)
    xaTable.form.extend!.defaultCheckedKeys = checked
    xaTable.form.extend!.treeKey = uuid()
}

defineExpose({
    getCheckedPermissionIds,
    resetTree,
    // 权限目录加载失败时不应把角色权限清空
    isPermissionTreeReady: () => permissionsData.value !== undefined,
})
</script>

<style scoped lang="scss">
:deep(.el-tree-node__content) {
    height: 28px;
}
</style>
