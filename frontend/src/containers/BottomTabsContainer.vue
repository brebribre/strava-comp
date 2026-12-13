<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import LearningComposerContainer from '@/containers/LearningComposerContainer.vue'
import IconAdd from '~icons/material-symbols/add-circle-outline-rounded'
import IconGroups from '~icons/material-symbols/groups-rounded'
import IconRecap from '~icons/material-symbols/insights'

/**
 * The phone's primary navigation, shaped like Strava's: a floating pill with icon-over-label
 * tabs, the current one sitting in its own darker pill. The middle slot isn't a page but the
 * one thing people do most from a phone here — sharing something they learned — so it opens
 * the composer wherever they are. The drawer still holds the full group list and logging out.
 */
const route = useRoute()
const router = useRouter()

const tabs = [
  { key: 'recap', label: 'Recap', icon: IconRecap, to: { name: 'recap' } },
  { key: 'add', label: 'Add', icon: IconAdd, to: null },
  { key: 'groups', label: 'Groups', icon: IconGroups, to: { name: 'groups' } },
] as const

const isComposing = ref(false)

/**
 * A tab owns everything under its path: /recap/Run keeps Recap lit, and /groups/5/feed or
 * an activity opened from a group's feed keeps Groups lit. While the composer is open, Add
 * is the lit one.
 */
function isActive(key: string): boolean {
  if (key === 'add') return isComposing.value
  if (isComposing.value) return false
  return route.path.startsWith(key === 'recap' ? '/recap' : '/groups')
}

function select(tab: (typeof tabs)[number]) {
  if (tab.to) router.push(tab.to)
  else isComposing.value = true
}

/** A new post lands on its group's feed, so it is the first thing on screen. */
function showPost(groupId: number) {
  router.push({ name: 'group-feed', params: { id: groupId } })
}
</script>

<template>
  <!-- One root, so the layout's `lg:hidden` lands on the bar and the composer together. -->
  <div>
    <!-- Floating, with the page showing around it. The home indicator's inset is paid as space
         under the bar, as Strava does, rather than inside it. -->
    <nav
      class="px-4 pt-1 pb-[max(0.5rem,calc(env(safe-area-inset-bottom)-0.25rem))]"
      aria-label="Primary"
    >
      <div
        class="flex items-stretch gap-1 rounded-full border border-line bg-surface p-1.5 shadow-lg shadow-shade"
      >
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          :aria-current="tab.to && isActive(tab.key) ? 'page' : undefined"
          :aria-haspopup="tab.to ? undefined : 'dialog'"
          :class="[
            'flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 rounded-full px-2',
            'transition-colors duration-(--duration-quick) active:scale-[0.97]',
            isActive(tab.key) ? 'bg-canvas text-accent-ink' : 'text-ink',
          ]"
          @click="select(tab)"
        >
          <component :is="tab.icon" class="size-7" aria-hidden="true" />
          <span class="text-xs font-semibold">{{ tab.label }}</span>
        </button>
      </div>
    </nav>

    <LearningComposerContainer
      v-if="isComposing"
      @posted="showPost"
      @close="isComposing = false"
    />
  </div>
</template>
