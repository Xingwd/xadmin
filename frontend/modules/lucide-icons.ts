import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { addTemplate, defineNuxtModule } from 'nuxt/kit'

export interface ModuleOptions {
  prefix?: string
}

/**
 * Expose the local Lucide icon name list to the app so the menu icon picker can
 * offer exactly the icons that are bundled by `@nuxt/icon` (no remote Iconify API).
 */
export default defineNuxtModule<ModuleOptions>({
  meta: {
    name: 'lucide-icons',
    configKey: 'lucideIcons',
  },
  setup(_options, nuxt) {
    const require = createRequire(import.meta.url)
    const iconsPath = require.resolve('@iconify-json/lucide/icons.json')
    const collection = JSON.parse(readFileSync(iconsPath, 'utf-8')) as {
      icons: Record<string, unknown>
    }
    const names = Object.keys(collection.icons).sort()

    addTemplate({
      filename: 'lucide-icon-names.ts',
      write: true,
      getContents: () =>
        `export const lucideIconNames = ${JSON.stringify(names)} as const\n`,
    })

    nuxt.options.alias ||= {}
    nuxt.options.alias['#lucide-icons'] = nuxt.options.buildDir + '/lucide-icon-names.ts'
  },
})
