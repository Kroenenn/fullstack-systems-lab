export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const response = await $fetch<{ results: unknown[] } | unknown[]>(`${config.apiBase}/api/routes/`)
  return Array.isArray(response) ? response : (response as { results: unknown[] }).results
})
