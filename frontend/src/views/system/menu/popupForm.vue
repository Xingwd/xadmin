<template>
    <el-dialog
        class="xa-operate-dialog"
        :close-on-click-modal="false"
        :destroy-on-close="true"
        :model-value="['Add', 'Edit'].includes(xaTable.form.operate!)"
        @close="xaTable.toggleForm"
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
                    <FormItem
                        type="remoteSelect"
                        prop="parent_id"
                        :label="t('system.menus.Parent menu')"
                        v-model="xaTable.form.items!.parent_id"
                        :placeholder="t('Click select')"
                        :input-attr="{
                            field: 'title',
                            pk: 'id',
                            remoteQueryKey: 'menus/options',
                            remoteQuery: readMenuOptions,
                        }"
                    />
                    <el-form-item prop="title" :label="t('system.menus.Title')">
                        <el-input
                            v-model="xaTable.form.items!.title"
                            :placeholder="t('Please input field', { field: t('system.menus.Title') })"
                        ></el-input>
                    </el-form-item>
                    <el-form-item prop="code" :label="t('system.menus.Code')">
                        <el-input v-model="xaTable.form.items!.code" :placeholder="t('system.menus.Code placeholder')"></el-input>
                    </el-form-item>
                    <FormItem
                        :label="t('system.menus.Item type')"
                        v-model="xaTable.form.items!.menu_item_type"
                        type="radio"
                        :input-attr="{
                            border: true,
                            content: {
                                dir: t('system.menus.type dir'),
                                tab: t('system.menus.type tab'),
                                iframe: t('system.menus.type iframe'),
                                link: t('system.menus.type link'),
                            },
                        }"
                    />
                    <el-form-item v-if="xaTable.form.items!.menu_item_type != 'link'" :label="t('system.menus.Path')">
                        <el-input v-model="xaTable.form.items!.path" :placeholder="t('system.menus.Path placeholder')"></el-input>
                    </el-form-item>
                    <el-form-item v-if="xaTable.form.items!.menu_item_type == 'tab'" :label="t('system.menus.Component')">
                        <el-input v-model="xaTable.form.items!.component" :placeholder="t('system.menus.Component placeholder')"></el-input>
                    </el-form-item>
                    <el-form-item v-if="['iframe', 'link'].includes(xaTable.form.items!.menu_item_type)" prop="url" :label="t('system.menus.Url')">
                        <el-input v-model="xaTable.form.items!.url" :placeholder="t('system.menus.Url placeholder')"></el-input>
                    </el-form-item>
                    <FormItem
                        v-if="xaTable.form.operate"
                        type="icon"
                        :label="t('system.menus.Icon')"
                        v-model="xaTable.form.items!.icon"
                        :input-attr="{ showIconName: true }"
                    />
                    <FormItem
                        type="remoteSelect"
                        prop="visibility_permission_id"
                        :label="t('system.menus.Visibility permission')"
                        v-model="xaTable.form.items!.visibility_permission_id"
                        :placeholder="t('system.menus.Visibility permission placeholder')"
                        :input-attr="{
                            pk: 'id',
                            field: 'title',
                            remoteQueryKey: 'permissions/options',
                            remoteQuery: readPermissionOptions,
                        }"
                        :attr="{ blockHelp: t('system.menus.Visibility permission help') }"
                    />
                    <el-form-item :label="t('system.menus.Remark')">
                        <el-input v-model="xaTable.form.items!.remark" type="textarea" :autosize="{ minRows: 2, maxRows: 5 }"></el-input>
                    </el-form-item>
                    <el-form-item :label="t('Weight')">
                        <el-input v-model="xaTable.form.items!.weight" type="number"></el-input>
                    </el-form-item>
                    <FormItem
                        :label="t('Cache')"
                        v-model="xaTable.form.items!.cache"
                        type="radio"
                        :input-attr="{ border: true, content: { false: t('Disable'), true: t('Enable') } }"
                    />
                    <FormItem
                        :label="t('State')"
                        v-model="xaTable.form.items!.status"
                        type="radio"
                        :input-attr="{ border: true, content: { false: t('Disable'), true: t('Enable') } }"
                    />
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
</template>

<script setup lang="ts">
import { reactive, ref, inject } from 'vue'
import { useI18n } from 'vue-i18n'
import type XaTableClass from '/@/utils/xaTable'
import FormItem from '/@/components/formItem/index.vue'
import { buildValidatorData } from '/@/utils/validate'
import type { FormInstance, FormItemRule } from 'element-plus'
import { useConfig } from '/@/stores/config'
import { MenusService, PermissionsService } from '/@/client'

const config = useConfig()
const formRef = ref<FormInstance>()
const xaTable = inject('xaTable') as XaTableClass

const { t } = useI18n()

// 选项接口返回数组，包装成 remoteSelect 期望的 { data } 结构
const readMenuOptions = async () => ({ data: await MenusService.readMenuOptions() })
const readPermissionOptions = async () => ({ data: await PermissionsService.readPermissionOptions() })

const rules: Partial<Record<string, FormItemRule[]>> = reactive({
    title: [buildValidatorData({ name: 'required', title: t('system.menus.Title') })],
    code: [buildValidatorData({ name: 'required', title: t('system.menus.Code') })],
    url: [buildValidatorData({ name: 'url', message: t('system.menus.Please enter the correct URL') })],
})
</script>
