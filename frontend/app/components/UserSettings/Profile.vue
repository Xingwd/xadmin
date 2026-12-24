<script setup lang="ts">
import { z } from 'zod'
import type { FormSubmitEvent } from '@nuxt/ui'
import type { UserUpdateMe } from '~/client'
import { accountErrorKey } from '~/utils/account-error'

const { t } = useI18n()
const auth = useAuthStore()
const toast = useToast()

const schema = z.object({
  full_name: z.string().max(30, { message: t('settings.errors.fullNameMax') }).optional(),
  email: z.email({ message: t('auth.validation.emailInvalid') }),
})

type FormState = z.input<typeof schema>

const state = reactive<FormState>({
  full_name: auth.user?.full_name ?? undefined,
  email: auth.user?.email ?? '',
})

const editing = ref(false)
const saving = ref(false)

const formDirty = computed(() => {
  const currentName = state.full_name ?? ''
  const originalName = auth.user?.full_name ?? ''
  const currentEmail = state.email ?? ''
  const originalEmail = auth.user?.email ?? ''
  return currentName !== originalName || currentEmail !== originalEmail
})

function startEditing() {
  state.full_name = auth.user?.full_name ?? undefined
  state.email = auth.user?.email ?? ''
  editing.value = true
}

function cancelEditing() {
  state.full_name = auth.user?.full_name ?? undefined
  state.email = auth.user?.email ?? ''
  editing.value = false
}

async function onSubmit(event: FormSubmitEvent<z.output<typeof schema>>) {
  if (saving.value || !formDirty.value) return
  saving.value = true
  try {
    const payload: UserUpdateMe = {}
    const nextName = event.data.full_name ?? ''
    const originalName = auth.user?.full_name ?? ''
    if (nextName !== originalName) {
      payload.full_name = event.data.full_name ?? null
    }
    if (event.data.email !== auth.user?.email) {
      payload.email = event.data.email
    }
    await auth.updateMe(payload)
    toast.add({ title: t('settings.profile.success'), color: 'success' })
    editing.value = false
  } catch (error) {
    toast.add({ title: t(accountErrorKey(error)), color: 'error' })
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="max-w-md pt-4">
    <h2 class="pb-4 text-lg font-semibold text-highlighted">
      {{ t('settings.profile.heading') }}
    </h2>

    <UForm :schema="schema" :state="state" class="flex flex-col gap-4" @submit="onSubmit">
      <UFormField v-if="editing" :label="t('settings.profile.fullName')" name="full_name">
        <UInput v-model="state.full_name" data-testid="full-name-input" type="text" class="w-full" />
      </UFormField>
      <UFormField v-else :label="t('settings.profile.fullName')">
        <p class="truncate py-2 text-highlighted" :class="{ 'text-muted': !state.full_name }">
          {{ state.full_name || t('settings.profile.na') }}
        </p>
      </UFormField>

      <UFormField v-if="editing" :label="t('settings.profile.email')" name="email">
        <UInput v-model="state.email" data-testid="email-input" type="email" class="w-full" />
      </UFormField>
      <UFormField v-else :label="t('settings.profile.email')">
        <p class="truncate py-2 text-highlighted">{{ state.email }}</p>
      </UFormField>

      <div class="flex gap-3">
        <template v-if="editing">
          <UButton
            type="submit"
            :loading="saving"
            :disabled="!formDirty"
            :label="t('settings.profile.save')"
          />
          <UButton
            type="button"
            color="neutral"
            variant="outline"
            :disabled="saving"
            :label="t('settings.profile.cancel')"
            @click="cancelEditing"
          />
        </template>
        <UButton
          v-else
          type="button"
          :label="t('settings.profile.edit')"
          @click="startEditing"
        />
      </div>
    </UForm>
  </div>
</template>
