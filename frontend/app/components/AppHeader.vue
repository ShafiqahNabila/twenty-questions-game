<script setup lang="ts">
import { Settings, ChevronRight } from 'lucide-vue-next'
const route = useRoute(); const { player } = useAuth(); const { status, show } = useSetup()
const title = computed(() => route.path==='/play' ? 'Game room' : route.path==='/leaderboard' ? 'Leaderboard' : route.path==='/profile' ? 'My profile' : 'Overview')
</script>
<template><header class="topbar"><div class="crumb"><span>Workspace</span><ChevronRight :size="14"/><strong>{{ title }}</strong></div><div class="top-actions"><span class="online-pill"><i></i> {{ status?.practice ? 'Practice host' : 'AI host ready' }}</span><button class="icon-button" aria-label="Settings" title="Settings" @click="show()"><Settings :size="18"/></button><div class="top-user"><div class="avatar small">{{ (player?.username || 'P').slice(0,1).toUpperCase() }}</div><span>{{ player?.username || 'Player' }}</span></div></div></header></template>
