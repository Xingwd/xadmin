import { defineConfig } from '@hey-api/openapi-ts'

export default defineConfig({
  input: './openapi.json',
  output: './app/client',

  plugins: [
    '@hey-api/client-fetch',
    { name: '@hey-api/typescript', case: 'preserve' },
    {
      name: '@hey-api/sdk',
      operations: {
        strategy: 'byTags',
        methods: 'static',
        containerName: '{{name}}Service',
        methodName: (name: string): string => name.replace(/^[^-]*-/, ''),
      },
    },
  ],
})
