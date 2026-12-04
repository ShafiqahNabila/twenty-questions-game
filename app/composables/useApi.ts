export interface GameLine { who: 'you' | 'host'; text: string }
export interface GameView {
  id: string; category: string; history: GameLine[]; used: number; max: number;
  status: 'playing' | 'won' | 'lost'; hint_ready: boolean; answer: string | null
}

export const useApi = () => {
  const config = useRuntimeConfig()
  const token = useCookie<string | null>('tq_token', {
  sameSite: 'lax',
  secure: !import.meta.dev
})
  const request = <T>(path: string, options: any = {}) => $fetch<T>(path, {
    baseURL: config.public.apiBase,
    ...options,
    headers: { ...(options.headers || {}), ...(token.value ? { Authorization: `Bearer ${token.value}` } : {}) }
  })
  return { request, token }
}
