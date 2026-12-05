const ALLOWED: Array<[string, RegExp]> = [
  ['GET', /^health$/],
  ['POST', /^auth\/(register|login|logout|forgot|reset)$/],
  ['GET', /^me$/],
  ['GET', /^me\/games$/],
  ['POST', /^me\/(username|password|delete)$/],
  ['POST', /^games$/],
  ['GET', /^games\/(latest|[a-f0-9]{32})$/],
  ['POST', /^games\/[a-f0-9]{32}\/(ask|guess|hint)$/],
  ['GET', /^leaderboard$/],
  ['GET', /^setup\/status$/],
  ['POST', /^setup\/(test-key|test-email|save)$/]
]

export default defineEventHandler((event) => {
  const path = getRouterParam(event, 'path') || ''
  if (!ALLOWED.some(([method, pattern]) => method === event.method && pattern.test(path))) {
    throw createError({ statusCode: 404, statusMessage: 'Not found' })
  }
  const { backendUrl } = useRuntimeConfig(event)
  return proxyRequest(event, `${backendUrl}/api/${path}${getRequestURL(event).search}`)
})
