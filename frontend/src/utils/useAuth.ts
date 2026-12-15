import { useMutation, useQuery, useQueryCache } from '@pinia/colada'
import { ElMessage } from 'element-plus'
import router from '/@/router'
import { LoginAccessTokenData, LoginService, UsersService } from '/@/client'
import { Local } from '/@/utils/storage'
import { ACCESS_TOKEN, USER_INFO } from '/@/stores/constant/cacheKey'
import { useNavTabs } from '/@/stores/navTabs'
import { useUserInfo } from '/@/stores/userInfo'
import { clearDynamicRoutes } from '/@/utils/router'

const isLoggedIn = () => {
    return Local.get(ACCESS_TOKEN) !== null
}

/** 清理本地会话：token、持久化的用户信息与标签页 */
const clearLocalSession = () => {
    Local.remove(ACCESS_TOKEN)
    clearDynamicRoutes()
    const navTabs = useNavTabs()
    navTabs.closeAllTab()
    navTabs.reset()
    useUserInfo().$reset()
    Local.remove(USER_INFO)
}

const useAuth = () => {
    const queryCache = useQueryCache()

    // 移除 /users/me 的缓存条目，避免旧会话的错误状态在重新登录后再次触发
    const resetUserQuery = () => {
        for (const entry of queryCache.getEntries({ key: ['users', 'me'], exact: true })) {
            queryCache.cancel(entry)
            queryCache.remove(entry)
        }
    }

    const clearSession = () => {
        clearLocalSession()
        resetUserQuery()
    }

    const { data: user, error: userQueryError } = useQuery({
        key: ['users', 'me'],
        query: () => UsersService.readUserMe(),
        enabled: isLoggedIn(),
    })

    const login = async (data: LoginAccessTokenData) => {
        const res = await LoginService.accessToken(data)
        Local.set(ACCESS_TOKEN, res.access_token)
    }

    const loginMutation = useMutation({
        mutation: login,
        onSuccess: () => {
            // 清除上一个会话可能残留的用户资料与查询缓存，等布局重新拉取 /users/me
            // 注意：不能清理 ACCESS_TOKEN，这里刚刚写入的是新登录的 token
            resetUserQuery()
            useNavTabs().closeAllTab()
            useUserInfo().$reset()
            Local.remove(USER_INFO)
            router.push({ name: '/' })
        },
        onError: (error: any) => {
            const msg = error.body?.detail || error.message || 'Login failed'
            ElMessage.error(msg)
        },
    })

    const logout = () => {
        clearSession()
        router.push({ name: 'login' })
    }

    return {
        loginMutation,
        logout,
        clearSession,
        user,
        userQueryError,
    }
}

export { clearLocalSession, isLoggedIn }
export default useAuth
