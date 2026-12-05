export interface GameLine { who: 'you' | 'host'; text: string }
export interface GameView {
  id: string; category: string; history: GameLine[]; used: number; max: number
  status: 'playing' | 'won' | 'lost'; hinted: boolean; hint_ready: boolean; answer: string | null
}

export const errorText = (error: any, fallback: string): string => {
  const detail = error?.data?.detail
  return typeof detail === 'string' && detail ? detail : fallback
}

export const useApi = () => {
  const request = <T = any>(path: string, options: Record<string, any> = {}) =>
    $fetch<T>(path, { baseURL: '/api', credentials: 'same-origin', ...options }) as Promise<T>
  return { request }
}
