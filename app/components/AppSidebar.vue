<script setup lang="ts">
import { House, Gamepad2, Trophy, UserRound, LogOut, Sparkles } from 'lucide-vue-next'
const route = useRoute(); const { player, logout } = useAuth()
const links = [{to:'/',label:'Overview',icon:House},{to:'/game/new',label:'Play game',icon:Gamepad2},{to:'/leaderboard',label:'Leaderboard',icon:Trophy},{to:'/profile',label:'My profile',icon:UserRound}]
</script>
<template>
  <aside class="sidebar">
    <NuxtLink to="/" class="brand"><span class="brand-mark"><Sparkles :size="21" /></span><span>twenty<span class="brand-accent">.</span><small>QUESTIONS</small></span></NuxtLink>
    <div class="side-label">MENU</div>
    <nav><NuxtLink v-for="item in links" :key="item.to" :to="item.to" class="nav-link" :class="{active: route.path===item.to || (item.to==='/game/new' && route.path.startsWith('/game/'))}"><component :is="item.icon" :size="18"/><span>{{ item.label }}</span><span v-if="item.to==='/game/new'" class="nav-dot"></span></NuxtLink></nav>
    <div class="sidebar-bottom"><div class="mini-player"><div class="avatar">{{ (player?.username || 'P').slice(0,1).toUpperCase() }}</div><div class="mini-info"><strong>{{ player?.username || 'Player' }}</strong><small>{{ player?.game_id || 'Your player ID' }}</small></div><button class="icon-button" title="Log out" @click="logout"><LogOut :size="17"/></button></div><div class="side-foot">THINK FAST. GUESS SMART.</div></div>
  </aside>
</template>
