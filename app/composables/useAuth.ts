export interface Player { id: string; email: string; username: string; game_id: string; games_played?: number; games_won?: number; win_rate?: number }
export const useAuth = () => {
  const { request, token } = useApi()
  const player = useState<Player | null>('player', () => null)
  const busy = useState('auth-busy', () => false)
  const error = useState<string | null>('auth-error', () => null)

  const login = async (identity: string, password: string) => {
    busy.value = true; error.value = null
    try {
      const result = await request<{ access_token: string; player: Player }>('/auth/login', { method: 'POST', body: { identity, password } })
      token.value = result.access_token; player.value = result.player
      await navigateTo('/')
    } catch (e: any) { error.value = e?.data?.detail || 'Unable to sign in. Please check your details.' }
    finally { busy.value = false }
  }
  const register = async (email: string, username: string, password: string) => {
    busy.value = true; error.value = null
    try {
      const result = await request<{ access_token: string; player: Player }>('/auth/register', { method: 'POST', body: { email, username, password } })
      token.value = result.access_token; player.value = result.player
      await navigateTo('/')
    } catch (e: any) { error.value = e?.data?.detail || 'Unable to create your account.' }
    finally { busy.value = false }
  }
  const logout = async () => { try { await request('/auth/logout', { method: 'POST' }) } catch {} token.value = null; player.value = null; await navigateTo('/auth/login') }
  const loadMe = async () => { if (!token.value) return; try { player.value = await request<Player>('/players/me') } catch { token.value = null; player.value = null } }
  return { player, token, busy, error, login, register, logout, loadMe }
}
