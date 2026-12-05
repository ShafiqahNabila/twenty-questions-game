<script setup lang="ts">
const { status, open, offline, load } = useSetup()
const ready = ref(false)
onMounted(async () => {
  await load()
  ready.value = true
})
const showPage = computed(() => ready.value && (!status.value || status.value.configured))
</script>

<template>
  <div>
    <div v-if="offline" class="offline-banner">
      The game server is not answering. Make sure it is running, then
      <button class="text-link" @click="load">try again</button>.
    </div>
    <NuxtPage v-if="showPage" />
    <div v-else-if="!ready" class="boot-screen">Starting Twenty Questions…</div>
    <SetupDialog v-if="open" />
  </div>
</template>
