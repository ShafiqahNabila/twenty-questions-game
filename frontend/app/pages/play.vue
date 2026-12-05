<script setup lang="ts">
import { ArrowLeft, Lightbulb, Send, Sparkles, CircleHelp, RotateCcw, Plus } from 'lucide-vue-next'
import type { GameLine, GameView } from '~/composables/useApi'

definePageMeta({ middleware: 'auth' })
const { request } = useApi()
const { hostProblem } = useSetup()
const { loadMe } = useAuth()

const game = ref<GameView | null>(null)
const text = ref('')
const mode = ref<'ask' | 'guess'>('ask')
const busy = ref(false)
const error = ref('')
const showWin = ref(false)
const resumed = ref(false)
const shake = ref(false)
const history = ref<HTMLElement | null>(null)

const article = computed(() => /^[aeiou]/.test(game.value?.category || '') ? 'an' : 'a')
const left = computed(() => game.value ? game.value.max - game.value.used : 0)
const danger = computed(() => game.value?.status === 'playing' && left.value <= 3)

const scrollDown = async () => {
  await nextTick()
  history.value?.scrollTo({ top: history.value.scrollHeight, behavior: 'smooth' })
}

const fail = (e: any, fallback: string) => {
  if (!hostProblem(e)) error.value = errorText(e, fallback)
}

const start = async () => {
  busy.value = true
  error.value = ''
  showWin.value = false
  resumed.value = false
  try {
    game.value = await request<GameView>('/games', { method: 'POST' })
  } catch (e) {
    fail(e, 'Could not start a game. Check that the game server is running.')
  } finally {
    busy.value = false
  }
}

const finished = (view: GameView) => {
  if (view.status === 'won') showWin.value = true
  if (view.status === 'lost') {
    shake.value = true
    setTimeout(() => { shake.value = false }, 700)
  }
  if (view.status !== 'playing') loadMe()
}

const play = async (action: 'ask' | 'guess' | 'hint') => {
  if (!game.value || busy.value) return
  const body = action === 'hint' ? undefined : { text: text.value.trim() }
  if (body && body.text.length < 2) return
  busy.value = true
  error.value = ''
  try {
    const view = await request<GameView>(`/games/${game.value.id}/${action}`, { method: 'POST', body })
    game.value = view
    if (action !== 'hint') text.value = ''
    finished(view)
    scrollDown()
  } catch (e) {
    fail(e, 'That move could not be played.')
  } finally {
    busy.value = false
  }
}

const answerClass = (line: GameLine) => line.who === 'host' && ['yes', 'no', 'sometimes', 'unclear'].includes(line.text)
  ? `answer answer-${line.text}` : ''

onMounted(async () => {
  busy.value = true
  try {
    const latest = await request<GameView | null>('/games/latest')
    if (latest && latest.status === 'playing') {
      game.value = latest
      resumed.value = latest.used > 0
      scrollDown()
    }
  } catch {}
  busy.value = false
  if (!game.value) await start()
})
</script>

<template>
  <div class="dashboard-layout">
    <AppSidebar />
    <main class="main-area">
      <AppHeader />
      <div class="page-content game-page">
        <div class="game-back">
          <NuxtLink to="/" class="back-link"><ArrowLeft :size="16" /> Back to overview</NuxtLink>
          <span v-if="resumed" class="resume-pill">Resumed your saved game</span>
          <span class="live-label"><i></i> LIVE GAME</span>
        </div>

        <div v-if="busy && !game" class="loading-card">Preparing your mystery…</div>
        <div v-else-if="game" class="game-layout">
          <section class="game-main">
            <div class="game-heading">
              <div>
                <div class="eyebrow dark-eyebrow">THE MYSTERY BEGINS</div>
                <h1>What am I?</h1>
                <p class="muted">Ask yes/no questions. Follow the clues. Make your guess.</p>
              </div>
              <div class="category-chip"><CircleHelp :size="16" /> It is {{ article }} {{ game.category }}</div>
            </div>

            <div class="progress-panel" :class="{ danger }">
              <div class="progress-meta"><span>QUESTION BUDGET</span><strong>{{ game.used }} <small>/ {{ game.max }}</small></strong></div>
              <div class="progress-track"><div class="progress-fill" :style="{ width: `${Math.min(100, game.used / game.max * 100)}%` }"></div></div>
              <div class="progress-foot">
                <span>{{ left }} moves remaining</span>
                <span>{{ game.hinted ? 'Hint used' : game.hint_ready ? 'Hint ready!' : 'Hint unlocks after 10' }}</span>
              </div>
            </div>

            <div class="conversation-card" :class="{ shake }">
              <div class="conversation-head">
                <div class="host-avatar"><Sparkles :size="17" /></div>
                <div><strong>Mystery Host</strong><small>Answers yes, no, sometimes or unclear</small></div>
                <span class="host-online"><i></i> {{ busy ? 'Thinking…' : 'Online' }}</span>
              </div>
              <div ref="history" class="chat-history">
                <div class="host-intro">
                  <div class="host-bubble">I've picked something for you. You have <b>20 moves</b>: every question, wrong guess and the hint costs one.</div>
                </div>
                <div v-for="(line, i) in game.history" :key="i" class="chat-line pop-in" :class="line.who">
                  <div v-if="line.who === 'host'" class="chat-avatar"><Sparkles :size="13" /></div>
                  <div class="chat-bubble" :class="answerClass(line)">{{ line.text }}</div>
                  <div v-if="line.who === 'you'" class="you-avatar">Y</div>
                </div>
                <div v-if="busy && game.status === 'playing'" class="chat-line host">
                  <div class="chat-avatar"><Sparkles :size="13" /></div>
                  <div class="chat-bubble typing"><i></i><i></i><i></i></div>
                </div>
                <div v-if="game.status === 'lost'" class="lost-banner">The round is over. The answer was <strong>{{ game.answer }}</strong>.</div>
              </div>

              <div v-if="game.status === 'playing'" class="composer">
                <div class="mode-switch">
                  <button :class="{ selected: mode === 'ask' }" @click="mode = 'ask'">Ask a question</button>
                  <button :class="{ selected: mode === 'guess' }" @click="mode = 'guess'">Make a guess</button>
                </div>
                <form class="composer-input" @submit.prevent="play(mode)">
                  <input v-model="text" maxlength="200" :disabled="busy"
                         :placeholder="mode === 'ask' ? 'e.g. Is it something you can eat?' : 'e.g. bicycle'" />
                  <button class="send-button" :disabled="busy || text.trim().length < 2" :aria-label="mode === 'ask' ? 'Ask' : 'Guess'"><Send :size="17" /></button>
                </form>
                <div class="composer-foot">
                  <span>{{ mode === 'ask' ? 'Keep it to a yes/no question.' : 'A wrong guess costs one move.' }}</span>
                  <span>{{ text.length }}/200</span>
                </div>
                <p v-if="error" class="error-text">{{ error }}</p>
              </div>
              <div v-else class="game-over-actions">
                <strong>{{ game.status === 'won' ? 'Brilliant deduction!' : 'Good effort! Try another one.' }}</strong>
                <button class="primary-button" @click="start"><RotateCcw :size="16" /> Play another round</button>
              </div>
            </div>
          </section>

          <aside class="game-aside">
            <div class="aside-card hint-card" :class="{ glow: game.hint_ready }">
              <div class="aside-icon"><Lightbulb :size="20" /></div>
              <div class="aside-kicker">NEED A LITTLE HELP?</div>
              <h3>A hint can change everything.</h3>
              <p>Unlock one clue after 10 moves. It costs a move and can be used once.</p>
              <button class="hint-button" :disabled="!game.hint_ready || busy" @click="play('hint')">
                <Lightbulb :size="16" /> {{ game.hinted ? 'Hint used' : game.hint_ready ? 'Reveal my hint' : 'Unlocks after 10 moves' }}
              </button>
              <small v-if="!game.hint_ready && !game.hinted && game.status === 'playing'">{{ Math.max(0, 10 - game.used) }} more moves until your hint</small>
            </div>
            <div class="aside-card tips-card">
              <div class="aside-kicker">QUICK STRATEGY</div>
              <h3>Ask better questions</h3>
              <ul>
                <li>Start broad: size, where it is found, what it is made of.</li>
                <li>Each answer should cut the possibilities in half.</li>
                <li>Fewer moves = more leaderboard points.</li>
              </ul>
            </div>
            <button v-if="game.status === 'playing'" class="secondary-button full" :disabled="busy" @click="start">
              <Plus :size="16" /> Start a fresh game
            </button>
            <div class="round-note"><Sparkles :size="17" /><span>Your game is saved after every move. Come back any time.</span></div>
          </aside>
        </div>
        <div v-else class="loading-card">{{ error || 'Starting a new round…' }} <button v-if="error" class="text-link" @click="start">Try again</button></div>
      </div>
    </main>
    <WinCelebration v-if="showWin && game" :answer="game.answer" :used="game.used" :max="game.max" @again="start" @close="showWin = false" />
  </div>
</template>
