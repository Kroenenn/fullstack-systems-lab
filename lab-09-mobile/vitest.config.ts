import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'url'

export default defineConfig({
  plugins: [vue()],
  test: {
    environment: 'happy-dom',
    globals: true,
  },
  resolve: {
    alias: {
      '~': fileURLToPath(new URL('.', import.meta.url)),
      // vue no es dependencia directa del proyecto (viene via nuxt) — apuntar al store pnpm
      'vue': fileURLToPath(new URL(
        'node_modules/.pnpm/vue@3.5.31_typescript@5.9.3/node_modules/vue/dist/vue.esm-bundler.js',
        import.meta.url,
      )),
    },
  },
})
