<script setup lang="ts">
import { Bell, ChevronRight } from 'lucide-vue-next'
const route = useRoute(); const { player } = useAuth()
const title = computed(() => route.path.startsWith('/game') ? 'Game room' : route.path==='/leaderboard' ? 'Leaderboard' : route.path==='/profile' ? 'My profile' : 'Overview')
</script>
<template><header class="topbar"><div class="crumb"><span>Workspace</span><ChevronRight :size="14"/><strong>{{ title }}</strong></div><div class="top-actions"><span class="online-pill"><i></i> All systems ready</span><button class="icon-button" aria-label="Notifications"><Bell :size="18"/></button><div class="top-user"><div class="avatar small">{{ (player?.username || 'P').slice(0,1).toUpperCase() }}</div><span>{{ player?.username || 'Player' }}</span></div></div></header></template>
