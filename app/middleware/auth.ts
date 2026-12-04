export default defineNuxtRouteMiddleware(async (to) => {
  const { token, loadMe } = useAuth()
  if (!token.value && to.path !== '/auth/login' && to.path !== '/auth/register' && to.path !== '/auth/forgot-password') return navigateTo('/auth/login')
  if (token.value) await loadMe()
})
