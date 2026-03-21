export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const id = getRouterParam(event, 'id')
  return $fetch(`${config.apiBase}/api/routes/${id}/`)
})
