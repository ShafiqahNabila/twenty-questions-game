<script setup lang="ts">
import { KeyRound, Mail, Eye, EyeOff, CheckCircle2, XCircle, X, ExternalLink } from 'lucide-vue-next'

const { status, open, reason, load } = useSetup()
const { request } = useApi()

const apiKey = ref('')
const showKey = ref(false)
const model = ref(status.value?.model && status.value.model !== 'practice' ? status.value.model : (status.value?.default_model || 'gpt-4o-mini'))
const keyState = ref<'idle' | 'testing' | 'ok' | 'bad'>('idle')
const keyMessage = ref('')
const testedFor = ref('')

const email = ref(status.value?.email || '')
const appPassword = ref('')
const otherProvider = ref(false)
const smtpHost = ref(status.value?.smtp_host || '')
const smtpPort = ref<number | null>(status.value?.smtp_port || 587)
const mailState = ref<'idle' | 'testing' | 'ok' | 'bad'>('idle')
const mailMessage = ref('')

const saving = ref(false)
const saveError = ref('')

const firstRun = computed(() => !status.value?.configured)
const keyTyped = computed(() => apiKey.value.trim().length > 0)
const fingerprint = computed(() => `${model.value.trim()}\n${apiKey.value.trim()}`)
const keyReady = computed(() => keyTyped.value
  ? keyState.value === 'ok' && testedFor.value === fingerprint.value
  : Boolean(status.value?.key_masked) || model.value.trim() === 'practice')

watch(fingerprint, () => {
  if (testedFor.value !== fingerprint.value && keyState.value !== 'testing') {
    keyState.value = 'idle'
    keyMessage.value = ''
  }
})

const mailBody = () => ({
  email: email.value.trim(),
  app_password: appPassword.value,
  smtp_host: otherProvider.value ? smtpHost.value.trim() : '',
  smtp_port: otherProvider.value ? smtpPort.value : null
})

const testKey = async () => {
  keyState.value = 'testing'
  keyMessage.value = ''
  const tried = fingerprint.value
  try {
    const result = await request<{ message: string }>('/setup/test-key', { method: 'POST', body: { api_key: apiKey.value.trim(), model: model.value.trim() } })
    keyState.value = 'ok'
    keyMessage.value = result.message
    testedFor.value = tried
  } catch (e) {
    keyState.value = 'bad'
    keyMessage.value = errorText(e, 'The key did not work.')
  }
}

const testEmail = async () => {
  mailState.value = 'testing'
  mailMessage.value = ''
  try {
    const result = await request<{ message: string }>('/setup/test-email', { method: 'POST', body: mailBody() })
    mailState.value = 'ok'
    mailMessage.value = result.message
  } catch (e) {
    mailState.value = 'bad'
    mailMessage.value = errorText(e, 'The test email could not be sent.')
  }
}

const save = async (skipEmail: boolean) => {
  saving.value = true
  saveError.value = ''
  try {
    await request('/setup/save', {
      method: 'POST',
      body: { api_key: apiKey.value.trim(), model: model.value.trim(), skip_email: skipEmail, ...(skipEmail ? {} : mailBody()) }
    })
    apiKey.value = ''
    appPassword.value = ''
    await load()
    reason.value = null
    open.value = false
  } catch (e) {
    saveError.value = errorText(e, 'Settings could not be saved.')
  } finally {
    saving.value = false
  }
}

const close = () => {
  if (!firstRun.value) {
    reason.value = null
    open.value = false
  }
}
</script>

<template>
  <div class="setup-backdrop" role="dialog" aria-modal="true" aria-labelledby="setup-title">
    <div class="setup-card">
      <button v-if="!firstRun" class="icon-button setup-close" aria-label="Close settings" @click="close"><X :size="18" /></button>
      <div class="eyebrow dark-eyebrow">{{ firstRun ? 'FIRST TIME ONLY' : 'SETTINGS' }}</div>
      <h2 id="setup-title">{{ firstRun ? 'Connect your AI host' : 'Game settings' }}</h2>
      <p class="muted">The host is an OpenAI model. You bring your own key; OpenAI charges your account (a game costs a fraction of a cent).</p>
      <p v-if="reason" class="error-text">{{ reason }}</p>

      <section class="setup-section">
        <div class="setup-label"><KeyRound :size="16" /> OpenAI API key <span class="req">required</span></div>
        <div class="password-wrap">
          <input v-model="apiKey" :type="showKey ? 'text' : 'password'" name="openai-api-key" autocomplete="new-password"
                 data-lpignore="true" data-1p-ignore spellcheck="false"
                 :placeholder="status?.key_masked ? `Saved: ${status.key_masked} (leave empty to keep)` : 'sk-…'" />
          <button type="button" class="reveal" :aria-label="showKey ? 'Hide key' : 'Show key'" @click="showKey = !showKey">
            <EyeOff v-if="showKey" :size="18" /><Eye v-else :size="18" />
          </button>
        </div>
        <a class="text-link small-link" href="https://platform.openai.com/api-keys" target="_blank" rel="noopener noreferrer">
          Where do I get a key? <ExternalLink :size="13" />
        </a>
        <details class="advanced">
          <summary>Advanced</summary>
          <label>Model</label>
          <input v-model="model" placeholder="gpt-4o-mini" />
          <small>Type <b>practice</b> to play free with a simple built-in host (no key needed).</small>
        </details>
        <div class="setup-row">
          <button class="secondary-button" :disabled="keyState === 'testing' || (!keyTyped && !status?.key_masked && model.trim() !== 'practice')" @click="testKey">
            {{ keyState === 'testing' ? 'Testing…' : 'Test key' }}
          </button>
          <span v-if="keyState === 'ok'" class="test-ok"><CheckCircle2 :size="16" /> {{ keyMessage }}</span>
          <span v-else-if="keyState === 'bad'" class="test-bad"><XCircle :size="16" /> {{ keyMessage }}</span>
        </div>
      </section>

      <section class="setup-section">
        <div class="setup-label"><Mail :size="16" /> Email for password reset <span class="opt">optional</span></div>
        <p class="setup-help">Only needed if you want <b>Forgot password</b> to work. The game sends reset links from this address.
          Use an <b>app password</b>, not your normal email password (Gmail: Google Account → Security → 2-Step Verification → App passwords).</p>
        <label>Email address</label>
        <input v-model="email" type="email" name="smtp-email" autocomplete="off" placeholder="you@gmail.com" />
        <label>Email app password</label>
        <input v-model="appPassword" type="password" name="smtp-app-password" autocomplete="new-password" data-lpignore="true" data-1p-ignore
               :placeholder="status?.mail_enabled ? 'Saved (leave empty to keep)' : '16-character app password'" />
        <button type="button" class="text-link small-link" @click="otherProvider = !otherProvider">
          {{ otherProvider ? 'Use the usual server for my provider' : 'Other provider? Set server and port' }}
        </button>
        <div v-if="otherProvider" class="setup-server">
          <div><label>SMTP server</label><input v-model="smtpHost" placeholder="smtp.example.com" /></div>
          <div><label>Port</label><input v-model.number="smtpPort" type="number" min="1" max="65535" /></div>
        </div>
        <div class="setup-row">
          <button class="secondary-button" :disabled="mailState === 'testing' || !email || !appPassword" @click="testEmail">
            {{ mailState === 'testing' ? 'Sending…' : 'Test email' }}
          </button>
          <span v-if="mailState === 'ok'" class="test-ok"><CheckCircle2 :size="16" /> {{ mailMessage }}</span>
          <span v-else-if="mailState === 'bad'" class="test-bad"><XCircle :size="16" /> {{ mailMessage }}</span>
        </div>
        <p class="setup-warning">Without email, a forgotten password cannot be recovered.</p>
      </section>

      <p v-if="saveError" class="error-text">{{ saveError }}</p>
      <div class="setup-actions">
        <button class="secondary-button" :disabled="!keyReady || saving" @click="save(true)">Skip email</button>
        <button class="primary-button" :disabled="!keyReady || saving" @click="save(false)">
          {{ saving ? 'Saving…' : 'Save and play' }}
        </button>
      </div>
      <p v-if="!keyReady" class="setup-foot">Save and play unlocks after <b>Test key</b> passes.</p>
      <p class="setup-foot">Your key is stored only on this computer and is never shown again in full.</p>
      <p v-if="!firstRun" class="setup-foot">Running from source? Values in <code>.env</code> take priority over what you save here.</p>
    </div>
  </div>
</template>
