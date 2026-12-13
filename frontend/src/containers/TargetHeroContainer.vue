<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import LearningComposerContainer from '@/containers/LearningComposerContainer.vue'
import { useAuth } from '@/hooks/useAuth'
import { useGroupTargets } from '@/hooks/useGroupTargets'
import { useViewport } from '@/hooks/useViewport'
import AppButton from '@/reusables/AppButton.vue'
import AppCard from '@/reusables/AppCard.vue'
import ProgressRing from '@/reusables/ProgressRing.vue'

/**
 * The "where I stand" block: one card per current target, each with my ring for this
 * period. A learning target's card is also where a post is written from.
 *
 * `showEdit` is off by default: on the summary this is a status glance, not a settings entry.
 */
withDefaults(defineProps<{ showEdit?: boolean; hideWhenUnset?: boolean }>(), {
  showEdit: false,
  hideWhenUnset: false,
})

const route = useRoute()
const router = useRouter()
const { athlete } = useAuth()

const { cards, isLoading } = useGroupTargets(
  () => Number(route.params.id),
  () => athlete.value?.athlete_id,
)
const { isMobile } = useViewport()
const ringSize = computed(() => (isMobile.value ? 150 : 190))
// Titles only earn their place once there is more than one card to tell apart.
const showTitles = computed(() => cards.value.length > 1)

const composing = ref(false)

function openSettings(targetId: number) {
  router.push({ name: 'group-settings-target-edit', params: { id: route.params.id, targetId } })
}
</script>

<template>
  <template v-if="!isLoading">
    <AppCard
      v-for="card in cards"
      v-show="card.me"
      :key="card.id"
      :title="showTitles ? card.title : undefined"
      class="animate-rise"
    >
      <div
        v-if="card.me"
        class="flex flex-col items-center gap-6 py-2 sm:flex-row sm:justify-center sm:gap-10"
      >
        <ProgressRing :percent="card.me.percent" :complete="card.me.is_complete" :size="ringSize">
          <span class="text-3xl font-bold tabular-nums text-ink">
            {{ card.me.completed }}<span class="text-ink-subtle">/{{ card.count }}</span>
          </span>
          <span class="mt-0.5 text-[11px] uppercase tracking-wider text-ink-subtle">
            {{ card.periodLabel }}
          </span>
        </ProgressRing>

        <div class="text-center sm:text-left">
          <p class="text-xl font-bold tracking-tight text-ink">{{ card.headline }}</p>
          <p class="mt-2 text-sm text-ink-muted">{{ card.terms }}</p>
          <p class="mt-1 text-sm text-ink-muted">{{ card.status }}</p>
          <div class="mt-3 flex flex-wrap justify-center gap-2 sm:justify-start">
            <AppButton
              v-if="card.kind === 'learning' && !card.isExpired"
              @click="composing = true"
            >
              Share what you learned
            </AppButton>
            <AppButton v-if="showEdit" variant="ghost" class="sm:-ml-3.5" @click="openSettings(card.id)">
              Edit target
            </AppButton>
          </div>
        </div>
      </div>
    </AppCard>
  </template>

  <LearningComposerContainer v-if="composing" @close="composing = false" />
</template>
