import router from '/@/router/index'
import { isNavigationFailure, NavigationFailureType } from 'vue-router'
import type { RouteRecordRaw, RouteLocationRaw } from 'vue-router'
import { ElNotification } from 'element-plus'
import { useConfig } from '/@/stores/config'
import { useNavTabs } from '/@/stores/navTabs'
import { closeShade } from '/@/utils/pageShade'
import { i18n } from '/@/lang/index'
import { compact, reverse } from 'lodash-es'
import { OperationLogsService } from '/@/client'

/**
 * 导航失败有错误消息的路由push
 * @param to — 导航位置，同 router.push
 */
export const routePush = async (to: RouteLocationRaw) => {
    try {
        const failure = await router.push(to)
        if (isNavigationFailure(failure, NavigationFailureType.aborted)) {
            ElNotification({
                message: i18n.global.t('utils.Navigation failed, navigation guard intercepted!'),
                type: 'error',
            })
        } else if (isNavigationFailure(failure, NavigationFailureType.duplicated)) {
            ElNotification({
                message: i18n.global.t('utils.Navigation failed, it is at the navigation target position!'),
                type: 'warning',
            })
        }
    } catch (error) {
        ElNotification({
            message: i18n.global.t('utils.Navigation failed, invalid route!'),
            type: 'error',
        })
        console.error(error)
    }
}

/**
 * 获取第一个菜单
 */
export const getFirstRoute = (routes: RouteRecordRaw[]): false | RouteRecordRaw => {
    const routerPaths: string[] = []
    const routers = router.getRoutes()
    routers.forEach((item) => {
        if (item.path) routerPaths.push(item.path)
    })
    let find: boolean | RouteRecordRaw = false
    for (const key in routes) {
        if (routes[key].meta?.type == 'menu_item' && routerPaths.indexOf(routes[key].path) !== -1) {
            return routes[key]
        } else if (routes[key].children && routes[key].children?.length) {
            find = getFirstRoute(routes[key].children!)
            if (find) return find
        }
    }
    return find
}

/**
 * 打开侧边菜单
 * @param menu 菜单数据
 */
export const onClickMenu = (menu: RouteRecordRaw) => {
    switch (menu.meta?.menu_item_type) {
        case 'iframe':
        case 'tab':
            routePush(menu.path)
            break
        case 'link':
            window.open(menu.path, '_blank')
            break

        default:
            ElNotification({
                message: i18n.global.t('utils.Navigation failed, the menu type is unrecognized!'),
                type: 'error',
            })
            break
    }

    if (['link', 'iframe'].includes(menu.meta?.menu_item_type as string)) {
        OperationLogsService.submitOperationLog({ menuCode: menu.name as string })
    }

    const config = useConfig()
    if (config.layout.shrink) {
        closeShade(() => {
            config.setLayout('menuCollapse', true)
        })
    }
}

const dynamicRouteRemovers: Array<() => void> = []

/** 移除本次会话动态注册的路由，用于登出或重新加载菜单 */
export const clearDynamicRoutes = () => {
    while (dynamicRouteRemovers.length) {
        const remove = dynamicRouteRemovers.pop()
        remove?.()
    }
}

/**
 * 处理路由
 */
export const handleRoute = (menus: any) => {
    // 先清理上一次会话的动态路由，避免换用户后旧菜单路径仍然可达
    clearDynamicRoutes()
    const viewsComponent = import.meta.glob('/src/views/**/*.vue')
    addRouteAll(viewsComponent, menus, '/')

    // 更新stores中的路由菜单数据
    const navTabs = useNavTabs()
    navTabs.setTabsViewRoutes(buildMenuRoutes(menus))
}

/**
 * 处理 /loading/:to 中携带的目标路径：
 * 已注册则跳转目标路径；未注册（无权限或不存在）则进入 404。
 * 返回 true 表示已处理跳转。
 */
export const redirectToPendingRoute = (toParam: string): boolean => {
    let target: anyObj
    try {
        target = JSON.parse(toParam)
    } catch {
        return false
    }
    if (!target?.path || target.path == '/') return false

    const resolved = router.resolve(target.path)
    const routeName = resolved.name ? String(resolved.name) : ''
    if (!routeName || ['mainLoading', 'notFound'].includes(routeName)) {
        router.replace({ name: 'notFound' })
        return true
    }
    routePush({ path: target.path, query: target.query ?? {} })
    return true
}

/**
 * 获取菜单的paths
 */
export const getMenuPaths = (menus: RouteRecordRaw[]): string[] => {
    let menuPaths: string[] = []
    menus.forEach((item) => {
        menuPaths.push(item.path)
        if (item.children && item.children.length > 0) {
            menuPaths = menuPaths.concat(getMenuPaths(item.children))
        }
    })
    return menuPaths
}

/**
 * 服务端已按权限过滤菜单，这里只负责把菜单转成前端路由结构
 */
const buildMenuRoutes = (menus: any, pathPrefix = '/'): RouteRecordRaw[] => {
    const routes: RouteRecordRaw[] = []
    for (const key in menus) {
        const menu = menus[key]
        const isExternal = ['link', 'iframe'].includes(menu.menu_item_type)
        if (menu.menu_item_type == 'tab' && !menu.component) {
            continue
        }
        if (isExternal && !menu.url) {
            continue
        }
        const currentPath = isExternal ? menu.url : pathPrefix + menu.path
        const children = menu.children && menu.children.length ? buildMenuRoutes(menu.children, pathPrefix) : []
        const isTab = menu.menu_item_type == 'tab'
        const isMenuDir = !isTab && !isExternal
        // 目录节点没有子菜单时跳过
        if (isMenuDir && !children.length) {
            continue
        }
        routes.push({
            path: currentPath,
            name: menu.code,
            component: menu.component,
            meta: {
                id: menu.id,
                title: menu.title,
                icon: menu.icon,
                cache: menu.cache,
                menu_item_type: menu.menu_item_type,
                type: isMenuDir ? 'menu_dir' : 'menu_item',
                url: menu.url,
                remark: menu.remark,
            },
            children: children,
        } as RouteRecordRaw)
    }
    return routes
}

/**
 * 动态添加路由-带子路由
 * @param viewsComponent
 * @param routes
 * @param parentName
 * @param analyticRelation 根据 name 从已注册路由分析父级路由
 */
export const addRouteAll = (viewsComponent: Record<string, any>, routes: any, parentName: string, analyticRelation = false) => {
    for (const idx in routes) {
        if ((routes[idx].menu_item_type == 'tab' && viewsComponent[routes[idx].component]) || routes[idx].menu_item_type == 'iframe') {
            addRouteItem(viewsComponent, routes[idx], parentName, analyticRelation)
        }

        if (routes[idx].children && routes[idx].children.length > 0) {
            addRouteAll(viewsComponent, routes[idx].children, parentName, analyticRelation)
        }
    }
}

/**
 * 动态添加路由
 * @param viewsComponent
 * @param route
 * @param parentName
 * @param analyticRelation 根据 name 从已注册路由分析父级路由
 */
export const addRouteItem = (viewsComponent: Record<string, any>, route: any, parentName: string, analyticRelation: boolean) => {
    let path = '',
        component
    if (route.menu_item_type == 'iframe') {
        path = '/iframe/' + encodeURIComponent(route.url)
        component = () => import('/@/layouts/router-view/iframe.vue')
    } else {
        path = parentName ? route.path : '/' + route.path
        component = viewsComponent[route.component]
    }

    if (route.menu_item_type == 'tab' && analyticRelation) {
        const parentNames = getParentNames(route.code ?? route.name)
        if (parentNames.length) {
            for (const key in parentNames) {
                if (router.hasRoute(parentNames[key])) {
                    parentName = parentNames[key]
                    break
                }
            }
        }
    }

    const routeBaseInfo: RouteRecordRaw = {
        path: path,
        name: route.code ?? route.name,
        component: component,
        meta: {
            title: route.title,
            icon: route.icon,
            cache: route.cache,
            menu_item_type: route.menu_item_type,
            type: route.menu_item_type == undefined ? 'menu_dir' : 'menu_item',
            url: route.url,
            addtab: true,
            remark: route.remark,
        },
    }
    const remove = parentName ? router.addRoute(parentName, routeBaseInfo) : router.addRoute(routeBaseInfo)
    dynamicRouteRemovers.push(remove)
}

/**
 * 根据name字符串，获取父级name组合的数组
 * @param name
 */
const getParentNames = (name: string) => {
    const names = compact(name.split('/'))
    const tempNames = []
    const parentNames = []
    for (const key in names) {
        tempNames.push(names[key])
        if (parseInt(key) != names.length - 1) {
            parentNames.push(tempNames.join('/'))
        }
    }
    return reverse(parentNames)
}
