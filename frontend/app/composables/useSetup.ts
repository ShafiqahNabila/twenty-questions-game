export interface SetupStatus {
  configured: boolean; practice: boolean; key_masked: string | null; model: string; default_model: string
  mail_enabled: boolean; email: string | null; smtp_host: string | null; smtp_port: number | null
}

export const useSetup = () => {
  const status = useState<SetupStatus | null>('setup-status', () => null)
  const open = useState('setup-open', () => false)
  const reason = useState<string | null>('setup-reason', () => null)
  const offline = useState('setup-offline', () => false)

  const load = async () => {
    try {
      status.value = await $fetch<SetupStatus>('/api/setup/status')
      offline.value = false
      if (!status.value.configured) open.value = true
    } catch {
      offline.value = true
    }
    return status.value
  }
  const show = (why?: string) => {
    reason.value = why || null
    open.value = true
  }
  const hostProblem = (error: any): boolean => {
    const code = error?.data?.code
    if (code === 'key_rejected' || error?.statusCode === 428 || error?.status === 428) {
      show(errorText(error, 'Add a working OpenAI key to keep playing.'))
      return true
    }
    return false
  }
  return { status, open, reason, offline, load, show, hostProblem }
}
