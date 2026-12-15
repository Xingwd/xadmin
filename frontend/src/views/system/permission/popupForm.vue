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
                    <el-form-item prop="code" :label="t('system.permissions.Code')">
                        <el-input
                            v-model="xaTable.form.items!.code"
                            :disabled="xaTable.form.operate == 'Edit'"
                            :placeholder="t('system.permissions.Code placeholder')"
                        ></el-input>
                        <div class="block-help">{{ t('system.permissions.Code help') }}</div>
                    </el-form-item>
                    <el-form-item prop="title" :label="t('system.permissions.Title')">
                        <el-input v-model="xaTable.form.items!.title"></el-input>
                    </el-form-item>
                    <el-form-item :label="t('system.permissions.Description')">
                        <el-input v-model="xaTable.form.items!.description" type="textarea" :autosize="{ minRows: 2, maxRows: 5 }"></el-input>
                    </el-form-item>
                    <FormItem
                        type="remoteSelect"
                        prop="menu_id"
                        :label="t('system.permissions.Menu group')"
                        v-model="xaTable.form.items!.menu_id"
                        :placeholder="t('Click select')"
                        :input-attr="{
                            pk: 'id',
                            field: 'title',
                            remoteQueryKey: 'menus/options',
                            remoteQuery: readMenuOptions,
                        }"
                        :attr="{ blockHelp: t('system.permissions.Menu group help') }"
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
import { MenusService } from '/@/client'

const config = useConfig()
const formRef = ref<FormInstance>()
const xaTable = inject('xaTable') as XaTableClass

const { t } = useI18n()

// 选项接口返回数组，包装成 remoteSelect 期望的 { data } 结构
const readMenuOptions = async () => ({ data: await MenusService.readMenuOptions() })

const rules: Partial<Record<string, FormItemRule[]>> = reactive({
    code: [buildValidatorData({ name: 'required', title: t('system.permissions.Code') })],
    title: [buildValidatorData({ name: 'required', title: t('system.permissions.Title') })],
})
</script>
