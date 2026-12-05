export interface Player {
  game_id: string; email: string; username: string; created_at: string
  games_played: number; games_won: number; win_rate: number; score: number; best: number | null
}

export const useAuth = () => {
  const { request } = useApi()
  const player = useState<Player | null>('player', () => null)
  const busy = useState('auth-busy', () => false)
  const error = useState<string | null>('auth-error', () => null)

  const signIn = async (path: string, body: Record<string, string>, fallback: string) => {
    busy.value = true
    error.value = null
    try {
      player.value = await request<Player>(path, { method: 'POST', body })
      await navigateTo('/')
    } catch (e) {
      error.value = errorText(e, fallback)
    } finally {
      busy.value = false
    }
  }
  const login = (identity: string, password: string) =>
    signIn('/auth/login', { identity, password }, 'Unable to sign in. Please check your details.')
  const register = (email: string, username: string, password: string) =>
    signIn('/auth/register', { email, username, password }, 'Unable to create your account.')
  const logout = async () => {
    try { await request('/auth/logout', { method: 'POST' }) } catch {}
    player.value = null
    await navigateTo('/auth/login')
  }
  const loadMe = async () => {
    try { player.value = await request<Player>('/me') } catch { player.value = null }
    return player.value
  }
  return { player, busy, error, login, register, logout, loadMe }
}
