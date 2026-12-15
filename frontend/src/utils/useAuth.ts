import { useMutation, useQuery } from '@pinia/colada'
import { ElMessage } from 'element-plus'
import router from '/@/router'
import { LoginAccessTokenData, LoginService, UsersService } from '/@/client'
import { Local } from '/@/utils/storage'
import { ACCESS_TOKEN, USER_INFO } from '/@/stores/constant/cacheKey'
import { useNavTabs } from '/@/stores/navTabs'
import { useUserInfo } from '/@/stores/userInfo'

const isLoggedIn = () => {
    return Local.get(ACCESS_TOKEN) !== null
}

/** 清理本地会话：token、持久化的用户信息与标签页 */
const clearSession = () => {
    Local.remove(ACCESS_TOKEN)
    useNavTabs().closeAllTab()
    useUserInfo().$reset()
    Local.remove(USER_INFO)
}

const useAuth = () => {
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
            // 清除上一个会话可能残留的用户资料，等布局重新拉取 /users/me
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
        user,
        userQueryError,
    }
}

export { isLoggedIn, clearSession }
export default useAuth
