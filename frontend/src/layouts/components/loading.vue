<template>
    <div>
        <div
            v-loading="true"
            element-loading-background="var(--xa-bg-color-overlay)"
            :element-loading-text="$t('utils.Loading')"
            class="default-main xa-main-loading"
        ></div>
        <div v-if="state.showReload" class="loading-footer">
            <el-button @click="refresh" type="warning">{{ $t('utils.Reload') }}</el-button>
        </div>
    </div>
</template>

<script setup lang="ts">
import { onUnmounted, reactive } from 'vue'
import router from '/@/router/index'
import { useNavTabs } from '/@/stores/navTabs'
import { getFirstRoute, routePush } from '/@/utils/router'
let timer: number

const navTabs = useNavTabs()
const state = reactive({
    maximumWait: 1000 * 6,
    showReload: false,
})

const refresh = () => {
    router.go(0)
}

if (navTabs.state.tabsViewRoutes?.length) {
    const to = router.currentRoute.value.params.to
    let redirected = false
    if (typeof to === 'string' && to) {
        const target = JSON.parse(to)
        const resolved = router.resolve(target.path)
        const routeName = resolved.name ? String(resolved.name) : ''
        if (!routeName || ['mainLoading', 'notFound'].includes(routeName)) {
            router.replace({ name: 'notFound' })
            redirected = true
        } else if (target.path != '/') {
            routePush({ path: target.path, query: target.query ?? {} })
            redirected = true
        }
    }

    if (!redirected) {
        let firstRoute = getFirstRoute(navTabs.state.tabsViewRoutes)
        if (firstRoute) routePush(firstRoute.path)
    }
}

timer = window.setTimeout(() => {
    state.showReload = true
}, state.maximumWait)

onUnmounted(() => {
    clearTimeout(timer)
})
</script>

<style scoped lang="scss">
.xa-main-loading {
    height: 300px;
    display: flex;
    align-items: center;
    justify-content: center;
}
.loading-footer {
    display: flex;
    align-items: center;
    justify-content: center;
}
</style>
