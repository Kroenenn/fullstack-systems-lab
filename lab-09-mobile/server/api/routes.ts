export default defineEventHandler(async () => {
  const base = process.env.NUXT_PUBLIC_API_BASE || 'http://localhost:8000'
  const data = await $fetch<{ count: number; results: unknown[] }>(`${base}/api/routes/`)
  return data.results ?? []
})
