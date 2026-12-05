export default defineNuxtRouteMiddleware(async () => {
  const { player, loadMe } = useAuth()
  if (!player.value) await loadMe()
  if (!player.value) return navigateTo('/auth/login')
})
