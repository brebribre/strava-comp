import { defineStore } from 'pinia'
import { ref } from 'vue'

/**
 * Bumped whenever a learning post is created, edited or deleted, so every view that
 * depends on posts — the feed, the target cards — reloads, whichever one the post was
 * made from.
 */
export const useLearningStore = defineStore('learning', () => {
  const revision = ref(0)

  function changed() {
    revision.value += 1
  }

  return { revision, changed }
})
