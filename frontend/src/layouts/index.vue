<template>
    <component :is="config.layout.layoutMode"></component>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useConfig } from '/@/stores/config'
import { useNavTabs } from '/@/stores/navTabs'
import { useSiteConfig } from '/@/stores/siteConfig'
import { useUserInfo } from '/@/stores/userInfo'
import { useRoute } from 'vue-router'
import Default from '/@/layouts/container/default.vue'
import Classic from '/@/layouts/container/classic.vue'
import Streamline from '/@/layouts/container/streamline.vue'
import Double from '/@/layouts/container/double.vue'
import { onMounted, onBeforeMount } from 'vue'
import { Session } from '/@/utils/storage'
import { handleRoute, getFirstRoute, routePush } from '/@/utils/router'
import router from '/@/router/index'
import { useEventListener } from '@vueuse/core'
import { BEFORE_RESIZE_LAYOUT } from '/@/stores/constant/cacheKey'
import { isEmpty } from 'lodash-es'
import { setNavTabsWidth } from '/@/utils/layout'
import useAuth, { clearSession, isLoggedIn } from '/@/utils/useAuth'
import { ElMessage } from 'element-plus'
import { ApiError } from '/@/client'

defineOptions({
    components: { Default, Classic, Streamline, Double },
})

const navTabs = useNavTabs()
const config = useConfig()
const route = useRoute()
const siteConfig = useSiteConfig()
const userInfo = useUserInfo()

const state = reactive({
    autoMenuCollapseLock: false,
})

const { user: currentUser, userQueryError } = useAuth()

const initialized = ref(false)

watch(currentUser, (newVal) => {
    if (!newVal || initialized.value) return
    initialized.value = true

    userInfo.dataFill(newVal)
    siteConfig.setUserInitialize(true)

    if (newVal?.menus) {
        handleRoute(newVal.menus)

        // 预跳转到上次路径
        if (route.params.to) {
            const lastRoute = JSON.parse(route.params.to as string)
            if (lastRoute.path != '/') {
                const resolved = router.resolve(lastRoute.path)
                const routeName = resolved.name ? String(resolved.name) : ''
                if (!routeName || ['mainLoading', 'notFound'].includes(routeName)) {
                    router.replace({ name: 'notFound' })
                    return
                }
                let query = !isEmpty(lastRoute.query) ? lastRoute.query : {}
                routePush({ path: lastRoute.path, query: query })
                return
            }
        }

        // 跳转到第一个菜单
        let firstRoute = getFirstRoute(navTabs.state.tabsViewRoutes)
        if (firstRoute) routePush(firstRoute.path)
    }
})

watch(
    userQueryError,
    (err) => {
        // 启动时 /users/me 失败说明本地 token 已失效（如数据重置后用户不存在）
        if (err instanceof ApiError && [400, 401, 403, 404].includes(err.status)) {
            clearSession()
            ElMessage.warning('登录状态已失效，请重新登录')
            router.replace({ name: 'login' })
        }
    },
    { immediate: true }
)

onMounted(() => {
    if (!isLoggedIn()) return router.push({ name: 'login' })

    siteConfig.dataFill({
        siteName: import.meta.env.VITE_SITE_NAME,
        userInitialize: false,
    })

    setNavTabsWidth()
    useEventListener(window, 'resize', setNavTabsWidth)
})
onBeforeMount(() => {
    onAdaptiveLayout()
    useEventListener(window, 'resize', onAdaptiveLayout)
})

const onAdaptiveLayout = () => {
    let defaultBeforeResizeLayout = {
        layoutMode: config.layout.layoutMode,
        menuCollapse: config.layout.menuCollapse,
    }
    let beforeResizeLayout = Session.get(BEFORE_RESIZE_LAYOUT)
    if (!beforeResizeLayout) Session.set(BEFORE_RESIZE_LAYOUT, defaultBeforeResizeLayout)

    const clientWidth = document.body.clientWidth
    if (clientWidth < 1024) {
        /**
         * 锁定窗口改变自动调整 menuCollapse
         * 避免已是小窗且打开了菜单栏时，意外的自动关闭菜单栏
         */
        if (!state.autoMenuCollapseLock) {
            state.autoMenuCollapseLock = true
            config.setLayout('menuCollapse', true)
        }
        config.setLayout('shrink', true)
        config.setLayoutMode('Classic')
    } else {
        state.autoMenuCollapseLock = false
        let beforeResizeLayoutTemp = beforeResizeLayout || defaultBeforeResizeLayout

        config.setLayout('menuCollapse', beforeResizeLayoutTemp.menuCollapse)
        config.setLayout('shrink', false)
        config.setLayoutMode(beforeResizeLayoutTemp.layoutMode)
    }
}
</script>
