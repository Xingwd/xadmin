import { realpathSync } from 'node:fs'
import { resolve } from 'node:path'
import vue from '@vitejs/plugin-vue'
import type { ConfigEnv, UserConfig } from 'vite'
import { loadEnv } from 'vite'
import { svgBuilder } from './src/components/icon/svg/index'
import { customHotUpdate, isProd } from './src/utils/vite'

const pathResolve = (dir: string): any => {
    return resolve(__dirname, '.', dir)
}

// 当 node_modules 是软链（如 git worktree 复用主仓依赖）时，
// 字体等资源位于软链目标目录，需要加入 Vite 的 fs 访问白名单
const fsAllow = (() => {
    const allowed = new Set<string>([pathResolve('./')])
    for (const dir of ['./node_modules', '../node_modules']) {
        try {
            allowed.add(realpathSync(pathResolve(dir)))
        } catch {
            // 依赖目录不存在时忽略
        }
    }
    return Array.from(allowed)
})()

// https://vitejs.cn/config/
const viteConfig = ({ mode }: ConfigEnv): UserConfig => {
    const { VITE_BASE_PATH } = loadEnv(mode, process.cwd())

    const alias: Record<string, string> = {
        '/@': pathResolve('./src/'),
        assets: pathResolve('./src/assets'),
        'vue-i18n': isProd(mode) ? 'vue-i18n/dist/vue-i18n.cjs.prod.js' : 'vue-i18n/dist/vue-i18n.cjs.js',
    }

    return {
        plugins: [vue(), svgBuilder('./src/assets/icons/'), customHotUpdate()],
        root: process.cwd(),
        resolve: { alias },
        base: VITE_BASE_PATH,
        server: {
            fs: {
                allow: fsAllow,
            },
        },
        build: {
            cssCodeSplit: false,
            sourcemap: false,
            emptyOutDir: true,
            chunkSizeWarningLimit: 1500,
            rollupOptions: {
                output: {
                    manualChunks: {
                        // 分包配置，配置完成自动按需加载
                        vue: ['vue', 'vue-router', 'pinia', '@pinia/colada', 'vue-i18n', 'element-plus'],
                        antv: ['@antv/g2'],
                    },
                },
            },
        },
    }
}

export default viteConfig
