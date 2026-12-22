<script setup lang="ts">
import type { FormSubmitEvent, TimelineItem } from '@nuxt/ui'
import type { LocationQueryValue } from 'vue-router'
import { z } from 'zod'
import type { OperationLogPublic, UpdatePassword, UserUpdateMe } from '~/client'
import { UsersService } from '~/client'
import { ApiError } from '~/utils/api-error'
import { getApiErrorMessage } from '~/utils/session'

defineOptions({ name: 'UserInfoView' })

const PAGE_SIZES = [10, 20, 50, 100] as const
const DEFAULT_PAGE = 1
const DEFAULT_LIMIT = 10

type PageSize = (typeof PAGE_SIZES)[number]

function isPageSize(value: number): value is PageSize {
  return (PAGE_SIZES as readonly number[]).includes(value)
}

interface LogQueryState {
  page: number
  limit: PageSize
}

function queryString(value: LocationQueryValue | LocationQueryValue[] | undefined): string | undefined {
  return typeof value === 'string' ? value : undefined
}

function readPage(value: LocationQueryValue | LocationQueryValue[] | undefined): number {
  const raw = queryString(value)
  if (!raw || !/^\d+$/.test(raw)) return DEFAULT_PAGE
  const page = Number(raw)
  return page >= 1 ? page : DEFAULT_PAGE
}

function readLimit(value: LocationQueryValue | LocationQueryValue[] | undefined): PageSize {
  const raw = queryString(value)
  const limit = raw && /^\d+$/.test(raw) ? Number(raw) : Number.NaN
  return isPageSize(limit) ? limit : DEFAULT_LIMIT
}

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const userStore = useUserStore()

const currentUser = computed(() => userStore.user)
const displayName = computed(() => currentUser.value?.full_name || currentUser.value?.email || '')

function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString(locale.value, { hour12: false })
}

// ---- 资料 ----
interface ProfileFormState {
  email: string
  full_name: string
}

const profileState = reactive<ProfileFormState>({
  email: '',
  full_name: '',
})
const savingProfile = ref(false)
const profileError = ref('')

const profileSchema = computed(() => z.object({
  email: z.string()
    .min(1, t('userInfo.profile.emailRequired'))
    .pipe(z.email(t('userInfo.profile.emailInvalid'))),
  full_name: z.string().trim().max(255, t('userInfo.profile.fullNameMax')),
}))

function resetProfileState() {
  const user = currentUser.value
  profileState.email = user?.email ?? ''
  profileState.full_name = user?.full_name ?? ''
}

watch(currentUser, resetProfileState, { immediate: true })

// 用户修改输入后清除上一次提交的服务端错误提示。
watch(() => [profileState.email, profileState.full_name], () => {
  profileError.value = ''
})

function mapProfileError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.detail === 'User with this email already exists') {
      return t('userInfo.errors.emailExists')
    }
    if (error.detail) return error.detail
  }
  const message = getApiErrorMessage(error)
  return message || t('userInfo.errors.profileFailed')
}

async function onSubmitProfile(event: FormSubmitEvent<ProfileFormState>) {
  if (savingProfile.value) return
  savingProfile.value = true
  profileError.value = ''
  try {
    const body: UserUpdateMe = {
      email: event.data.email,
      full_name: event.data.full_name.trim() || null,
    }
    await UsersService.updateUserMe({ body })
    // 立即生效：刷新 /users/me，顶栏姓名与侧边栏菜单同步更新。
    await userStore.refreshMe()
    toast.add({
      title: t('userInfo.toast.profileSaved'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
  }
  catch (error) {
    profileError.value = mapProfileError(error)
  }
  finally {
    savingProfile.value = false
  }
}

// ---- 密码 ----
interface PasswordFormState {
  current_password: string
  new_password: string
  confirm_password: string
}

const passwordFormRef = useTemplateRef('passwordFormRef')
const passwordState = reactive<PasswordFormState>({
  current_password: '',
  new_password: '',
  confirm_password: '',
})
const savingPassword = ref(false)
const passwordError = ref('')

watch(
  () => [
    passwordState.current_password,
    passwordState.new_password,
    passwordState.confirm_password,
  ],
  () => {
    passwordError.value = ''
  },
)

const passwordSchema = computed(() => z.object({
  current_password: z.string()
    .min(1, t('userInfo.password.currentRequired'))
    .pipe(z.string().min(8, t('userInfo.password.length')).max(128, t('userInfo.password.length'))),
  new_password: z.string()
    .min(1, t('userInfo.password.newRequired'))
    .pipe(z.string().min(8, t('userInfo.password.length')).max(128, t('userInfo.password.length'))),
  confirm_password: z.string().min(1, t('userInfo.password.confirmRequired')),
}).refine(data => data.new_password === data.confirm_password, {
  message: t('userInfo.password.confirmMismatch'),
  path: ['confirm_password'],
}))

function mapPasswordError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.detail === 'Incorrect password') {
      return t('userInfo.errors.incorrectPassword')
    }
    if (error.detail === 'New password cannot be the same as the current one') {
      return t('userInfo.errors.samePassword')
    }
    if (error.detail) return error.detail
  }
  const message = getApiErrorMessage(error)
  return message || t('userInfo.errors.passwordFailed')
}

async function onSubmitPassword(event: FormSubmitEvent<PasswordFormState>) {
  if (savingPassword.value) return
  savingPassword.value = true
  passwordError.value = ''
  try {
    const body: UpdatePassword = {
      current_password: event.data.current_password,
      new_password: event.data.new_password,
    }
    await UsersService.updatePasswordMe({ body })
    passwordState.current_password = ''
    passwordState.new_password = ''
    passwordState.confirm_password = ''
    passwordFormRef.value?.clear()
    toast.add({
      title: t('userInfo.toast.passwordChanged'),
      color: 'success',
      icon: 'i-lucide-circle-check',
    })
  }
  catch (error) {
    passwordError.value = mapPasswordError(error)
  }
  finally {
    savingPassword.value = false
  }
}

// ---- 本人操作日志 ----
const queryParams = computed<LogQueryState>(() => ({
  page: readPage(route.query.page),
  limit: readLimit(route.query.limit),
}))

const apiQuery = computed(() => ({
  skip: (queryParams.value.page - 1) * queryParams.value.limit,
  limit: queryParams.value.limit,
}))

function updateQuery(patch: Partial<LogQueryState>) {
  const next: LogQueryState = { ...queryParams.value, ...patch }
  const query: Record<string, string> = {}
  if (next.page !== DEFAULT_PAGE) query.page = String(next.page)
  if (next.limit !== DEFAULT_LIMIT) query.limit = String(next.limit)
  void router.replace({ query })
}

const {
  data: logsPage,
  status: logsStatus,
  error: logsError,
  refresh: refreshLogs,
} = useAsyncData(
  'routine-user-info:logs',
  () => UsersService.readUserOperationLogs({ query: apiQuery.value }),
  { watch: [() => route.query] },
)

const logs = computed<OperationLogPublic[]>(() => logsPage.value?.data ?? [])
const logCount = computed(() => logsPage.value?.count ?? 0)
const logsLoading = computed(() => logsStatus.value === 'pending')
const logsErrorMessage = computed(() =>
  logsStatus.value === 'error' ? getApiErrorMessage(logsError.value) : '',
)

const timelineItems = computed<TimelineItem[]>(() =>
  logs.value.map(log => ({
    date: formatDateTime(log.created_at),
    title: log.title || '—',
    description: log.request_path || undefined,
    icon: 'i-lucide-activity',
  })),
)

function onPageChange(page: number) {
  updateQuery({ page })
}

function onLimitChange(value: number | string) {
  const limit = Number(value)
  if (!isPageSize(limit)) return
  updateQuery({ limit, page: DEFAULT_PAGE })
}

// 被 KeepAlive 缓存：离开再回来时刷新日志，避免停留在旧数据。
let activatedOnce = false
onActivated(() => {
  if (!activatedOnce) {
    activatedOnce = true
    return
  }
  void refreshLogs()
})
</script>

<template>
  <div class="space-y-6 p-6">
    <div class="grid gap-6 lg:grid-cols-2">
      <!-- 左侧：用户资料与表单 -->
      <div class="space-y-6">
        <UCard>
          <template #header>
            <div class="flex items-center gap-3">
              <UAvatar
                :alt="displayName"
                size="xl"
                icon="i-lucide-user-round"
              />
              <div class="min-w-0">
                <p
                  class="truncate text-lg font-semibold text-highlighted"
                >
                  {{ displayName }}
                </p>
                <p
                  class="truncate text-sm text-muted"
                >
                  {{ currentUser?.email }}
                </p>
              </div>
            </div>
          </template>

          <dl class="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-2 text-sm">
            <dt class="text-muted">
              {{ t('userInfo.summary.email') }}
            </dt>
            <dd data-testid="user-info-summary-email-value">
              {{ currentUser?.email || '—' }}
            </dd>
            <dt class="text-muted">
              {{ t('userInfo.summary.fullName') }}
            </dt>
            <dd data-testid="user-info-summary-full-name">
              {{ currentUser?.full_name || '—' }}
            </dd>
            <dt class="text-muted">
              {{ t('userInfo.summary.roles') }}
            </dt>
            <dd>
              <div
                v-if="currentUser?.roles?.length"
                class="flex flex-wrap gap-1"
              >
                <UBadge
                  v-for="role in currentUser.roles"
                  :key="role.id"
                  color="primary"
                  variant="subtle"
                  size="sm"
                  :label="role.name"
                />
              </div>
              <span
                v-else
                class="text-muted"
              >{{ t('userInfo.summary.noRoles') }}</span>
            </dd>
            <dt class="text-muted">
              {{ t('userInfo.summary.lastLoginAt') }}
            </dt>
            <dd>{{ formatDateTime(currentUser?.last_login_at) }}</dd>
            <dt class="text-muted">
              {{ t('userInfo.summary.createdAt') }}
            </dt>
            <dd>{{ formatDateTime(currentUser?.created_at) }}</dd>
          </dl>
        </UCard>

        <UCard>
          <template #header>
            <h2 class="text-base font-semibold text-highlighted">
              {{ t('userInfo.profile.title') }}
            </h2>
          </template>

          <UForm
            :schema="profileSchema"
            :state="profileState"
            class="space-y-4"
            @submit="onSubmitProfile"
          >
            <UAlert
              v-if="profileError"
              color="error"
              icon="i-lucide-circle-alert"
              :title="profileError"
              role="alert"
            />

            <UFormField
              :label="t('userInfo.profile.email')"
              name="email"
              required
            >
              <UInput
                v-model="profileState.email"
                type="email"
                autocomplete="email"
                :placeholder="t('userInfo.profile.emailPlaceholder')"
                class="w-full"
              />
            </UFormField>

            <UFormField
              :label="t('userInfo.profile.fullName')"
              name="full_name"
            >
              <UInput
                v-model="profileState.full_name"
                :placeholder="t('userInfo.profile.fullNamePlaceholder')"
                class="w-full"
              />
            </UFormField>

            <div class="flex justify-end">
              <UButton
                type="submit"
                :loading="savingProfile"
                :label="savingProfile ? t('common.saving') : t('userInfo.profile.save')"
              />
            </div>
          </UForm>
        </UCard>

        <UCard>
          <template #header>
            <h2 class="text-base font-semibold text-highlighted">
              {{ t('userInfo.password.title') }}
            </h2>
          </template>

          <UForm
            ref="passwordFormRef"
            :schema="passwordSchema"
            :state="passwordState"
            class="space-y-4"
            @submit="onSubmitPassword"
          >
            <UAlert
              v-if="passwordError"
              color="error"
              icon="i-lucide-circle-alert"
              :title="passwordError"
              role="alert"
            />

            <UFormField
              :label="t('userInfo.password.current')"
              name="current_password"
              required
            >
              <UInput
                v-model="passwordState.current_password"
                type="password"
                autocomplete="current-password"
                :placeholder="t('userInfo.password.currentPlaceholder')"
                class="w-full"
              />
            </UFormField>

            <UFormField
              :label="t('userInfo.password.new')"
              name="new_password"
              required
            >
              <UInput
                v-model="passwordState.new_password"
                type="password"
                autocomplete="new-password"
                :placeholder="t('userInfo.password.newPlaceholder')"
                class="w-full"
              />
            </UFormField>

            <UFormField
              :label="t('userInfo.password.confirm')"
              name="confirm_password"
              required
            >
              <UInput
                v-model="passwordState.confirm_password"
                type="password"
                autocomplete="new-password"
                :placeholder="t('userInfo.password.confirmPlaceholder')"
                class="w-full"
              />
            </UFormField>

            <div class="flex justify-end">
              <UButton
                type="submit"
                :loading="savingPassword"
                :label="savingPassword ? t('common.saving') : t('userInfo.password.submit')"
              />
            </div>
          </UForm>
        </UCard>
      </div>

      <!-- 右侧：本人操作日志时间线 -->
      <UCard>
        <template #header>
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-base font-semibold text-highlighted">
              {{ t('userInfo.logs.title') }}
            </h2>
            <UButton
              icon="i-lucide-refresh-cw"
              color="neutral"
              variant="outline"
              size="sm"
              :aria-label="t('userInfo.logs.refresh')"
              :loading="logsLoading"
              @click="refreshLogs()"
            />
          </div>
        </template>

        <UAlert
          v-if="logsErrorMessage"
          color="error"
          icon="i-lucide-circle-alert"
          :title="t('userInfo.logs.loadFailed')"
          :description="logsErrorMessage"
        >
          <template #actions>
            <UButton
              color="error"
              variant="outline"
              size="xs"
              :label="t('common.retry')"
              @click="refreshLogs()"
            />
          </template>
        </UAlert>

        <template v-else>
          <div
            v-if="logsLoading && !logs.length"
            class="space-y-3"
          >
            <USkeleton
              v-for="index in 4"
              :key="index"
              class="h-10 w-full"
            />
          </div>
          <UTimeline
            v-else-if="timelineItems.length"
            :items="timelineItems"
            data-testid="user-info-timeline"
          />
          <p
            v-else
            class="py-6 text-center text-sm text-muted"
            data-testid="user-info-logs-empty"
          >
            {{ t('userInfo.logs.empty') }}
          </p>
        </template>

        <template #footer>
          <div class="flex flex-wrap items-center justify-between gap-3">
            <USelect
              :model-value="queryParams.limit"
              :items="PAGE_SIZES.map(size => ({
                label: t('userInfo.logs.perPage', { size }),
                value: size,
              }))"
              class="w-36"
              data-testid="user-info-page-size"
              @update:model-value="onLimitChange"
            />
            <UPagination
              :page="queryParams.page"
              :items-per-page="queryParams.limit"
              :total="logCount"
              @update:page="onPageChange"
            />
          </div>
        </template>
      </UCard>
    </div>
  </div>
</template>
