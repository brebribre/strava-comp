<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { useAuth } from '@/hooks/useAuth'
import { useFormat } from '@/hooks/useFormat'
import { useGroupTargets } from '@/hooks/useGroupTargets'
import AppAlert from '@/reusables/AppAlert.vue'
import AppAvatar from '@/reusables/AppAvatar.vue'
import AppCard from '@/reusables/AppCard.vue'
import SportLoader from '@/reusables/SportLoader.vue'
import IconDone from '~icons/material-symbols/check-circle-rounded'

/**
 * Everyone else's standing, for the current period only — one mark per current target.
 *
 * Reads the same progress endpoint the cards above it do, rather than the weekly history:
 * the question here is "where is everyone this week", which is exactly what progress
 * answers, and it keeps the two panels from disagreeing.
 */
const route = useRoute()
const { athlete } = useAuth()

const { others, hasTargets, sharedPeriodLabel, isLoading, error } = useGroupTargets(
  () => Number(route.params.id),
  () => athlete.value?.athlete_id,
)
const { initials } = useFormat()
// With one target a bare count is enough; with several, each mark says which it is.
const labelled = computed(() => (others.value[0]?.cells.length ?? 0) > 1)
</script>

<template>
  <AppCard v-if="hasTargets" title="Others">
    <template #actions>
      <span v-if="sharedPeriodLabel" class="text-xs text-ink-subtle">{{ sharedPeriodLabel }}</span>
    </template>

    <AppAlert v-if="error" tone="error">{{ error }}</AppAlert>
    <SportLoader v-else-if="isLoading" :size="36" class="py-6" />

    <p v-else-if="!others.length" class="py-2 text-sm text-ink-subtle">
      No one else in this group yet.
    </p>

    <ul v-else class="divide-y divide-line">
      <li v-for="member in others" :key="member.athleteId" class="py-3 first:pt-0 last:pb-0">
        <div class="flex items-center gap-3">
          <AppAvatar :initials="initials(member.name)" :color-seed="member.athleteId" />
          <p class="min-w-0 flex-1 truncate text-sm font-medium text-ink">{{ member.name }}</p>

          <!-- One target: the mark sits at the end of the name's line. -->
          <template v-if="!labelled">
            <IconDone
              v-if="member.cells[0]?.isComplete"
              class="size-6 shrink-0 text-accent-ink"
              :aria-label="`${member.name} has hit the target`"
            />
            <span v-else-if="member.cells[0]" class="shrink-0 text-sm tabular-nums text-ink-muted">
              {{ member.cells[0].completed }}<span class="text-ink-subtle">/{{ member.cells[0].count }}</span>
            </span>
          </template>
        </div>

        <!-- Several targets: they get their own row under the name, one tile each, so
             neither the name nor a target's label has to be cut short to fit. -->
        <div
          v-if="labelled"
          class="mt-2 grid gap-2 pl-12 sm:max-w-lg"
          :style="{ gridTemplateColumns: `repeat(${member.cells.length}, minmax(0, 1fr))` }"
        >
          <div
            v-for="cell in member.cells"
            :key="cell.targetId"
            class="flex min-w-0 flex-col items-start gap-0.5 rounded-md bg-raised px-2.5 py-2"
          >
            <span v-if="cell.isComplete" class="flex items-center gap-1 text-sm font-semibold text-accent-ink">
              <IconDone class="size-4" aria-hidden="true" /> Done
            </span>
            <span v-else class="text-sm tabular-nums text-ink">
              {{ cell.completed }}<span class="text-ink-subtle">/{{ cell.count }}</span>
            </span>
            <span class="line-clamp-2 break-words text-2xs uppercase tracking-wide text-ink-subtle">
              {{ cell.label }}
            </span>
          </div>
        </div>
      </li>
    </ul>
  </AppCard>
</template>
