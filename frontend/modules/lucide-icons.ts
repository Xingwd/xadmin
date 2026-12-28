import { icons as lucideCollection } from '@iconify-json/lucide'
import { addTemplate, defineNuxtModule } from 'nuxt/kit'

/** Bare local Lucide icon names (e.g. `star`), shared with the menu icon picker. */
export const lucideIconNames = Object.keys(lucideCollection.icons).sort()

/** `@nuxt/icon` client bundle entries (`lucide:star`), bundled locally. */
export const lucideCollectionIcons = lucideIconNames.map((name) => `lucide:${name}`)

/**
 * Expose the local Lucide icon name list to the app so the menu icon picker can
 * offer exactly the icons that are bundled by `@nuxt/icon` (no remote Iconify API).
 */
export default defineNuxtModule({
  meta: {
    name: 'lucide-icons',
    configKey: 'lucideIcons',
  },
  setup(_options, nuxt) {
    addTemplate({
      filename: 'lucide-icon-names.ts',
      write: true,
      getContents: () =>
        `export const lucideIconNames = ${JSON.stringify(lucideIconNames)} as const\n`,
    })

    nuxt.options.alias ||= {}
    nuxt.options.alias['#lucide-icons'] = nuxt.options.buildDir + '/lucide-icon-names.ts'
  },
})
