import { defineConfig } from '@hey-api/openapi-ts'

export default defineConfig({
  input: './openapi.json',
  output: {
    path: './app/client',
    // 生成物进 git 且原样提交；不额外格式化
    postProcess: [],
  },
  plugins: [
    // throwOnError 属于 client 插件（0.63 起从 sdk 移过来）；401/403 走 response 拦截器
    { name: '@hey-api/client-fetch', throwOnError: true },
    {
      name: '@hey-api/sdk',
      responseStyle: 'data',
      operations: {
        strategy: 'byTags',
        containerName: '{{name}}Service',
        methods: 'static',
        // methodName 只收到 name 字符串；剥掉 operationId 的 `<tag>-` 前缀
        methodName: (name: string) => name.replace(/^[^-]*-/, ''),
      },
    },
  ],
})
