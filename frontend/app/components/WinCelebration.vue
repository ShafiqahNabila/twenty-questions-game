<script setup lang="ts">
import { Trophy, ArrowRight } from 'lucide-vue-next'

const props = defineProps<{ answer: string | null; used: number; max: number }>()
const emit = defineEmits<{ again: []; close: [] }>()

const canvas = ref<HTMLCanvasElement | null>(null)
const points = computed(() => props.max + 1 - props.used)
const shown = ref(0)
let frame = 0
let cleanup = () => {}

const COLORS = ['#7557e8', '#9c83ff', '#20a879', '#ffb547', '#ff6b8b', '#4cc3ff']

onMounted(() => {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const start = performance.now()
  const countUp = (now: number) => {
    shown.value = Math.min(points.value, Math.round(((now - start) / 900) * points.value))
    if (shown.value < points.value) requestAnimationFrame(countUp)
  }
  requestAnimationFrame(countUp)
  if (reduced || !canvas.value) return
  const el = canvas.value
  const ctx = el.getContext('2d')
  if (!ctx) return
  const resize = () => { el.width = window.innerWidth; el.height = window.innerHeight }
  resize()
  window.addEventListener('resize', resize)
  cleanup = () => window.removeEventListener('resize', resize)
  const pieces = Array.from({ length: 160 }, (_, i) => ({
    x: el.width / 2 + (Math.random() - 0.5) * 120,
    y: el.height * 0.45,
    vx: (Math.random() - 0.5) * 16,
    vy: -Math.random() * 16 - 6,
    size: 6 + Math.random() * 7,
    turn: Math.random() * Math.PI,
    spin: (Math.random() - 0.5) * 0.3,
    color: COLORS[i % COLORS.length]!,
    star: i % 5 === 0
  }))
  const draw = (now: number) => {
    const age = now - start
    ctx.clearRect(0, 0, el.width, el.height)
    ctx.globalAlpha = Math.max(0, 1 - Math.max(0, age - 3200) / 1200)
    for (const p of pieces) {
      p.vy += 0.35
      p.vx *= 0.99
      p.x += p.vx
      p.y += p.vy
      p.turn += p.spin
      ctx.save()
      ctx.translate(p.x, p.y)
      ctx.rotate(p.turn)
      ctx.fillStyle = p.color
      if (p.star) {
        ctx.font = `${p.size * 2}px sans-serif`
        ctx.fillText('✦', -p.size, p.size)
      } else {
        ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2)
      }
      ctx.restore()
    }
    if (age < 4400) frame = requestAnimationFrame(draw)
    else ctx.clearRect(0, 0, el.width, el.height)
  }
  frame = requestAnimationFrame(draw)
})
onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  cleanup()
})
</script>

<template>
  <div class="win-overlay" role="dialog" aria-modal="true" aria-label="You won">
    <canvas ref="canvas" class="confetti-canvas" aria-hidden="true" />
    <div class="win-modal pop-in">
      <div class="win-trophy bounce"><Trophy :size="43" /></div>
      <div class="eyebrow dark-eyebrow">MYSTERY SOLVED</div>
      <h2>You got it!</h2>
      <p>It was <strong class="win-answer">{{ answer }}</strong>. You needed {{ used }} of {{ max }} moves.</p>
      <div class="win-points"><span>+{{ shown }}</span><small>leaderboard points</small></div>
      <button class="primary-button full" @click="emit('again')">Play another round <ArrowRight :size="16" /></button>
      <button class="text-link centered" @click="emit('close')">Back to the game</button>
    </div>
  </div>
</template>
