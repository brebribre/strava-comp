<script setup lang="ts">
import { useRoute } from 'vue-router'

import { useAuth } from '@/hooks/useAuth'
import { useTargetHistory } from '@/hooks/useTargetHistory'
import AppAlert from '@/reusables/AppAlert.vue'
import AppCard from '@/reusables/AppCard.vue'
import EmptyState from '@/reusables/EmptyState.vue'
import SegmentedControl from '@/reusables/SegmentedControl.vue'
import SportLoader from '@/reusables/SportLoader.vue'

/**
 * Past weeks against a running target, one row per week and one column per person:
 * who did what, at a glance. A hit is drawn in the accent; a miss stays plain.
 */
const route = useRoute()
const { athlete } = useAuth()
const { options, selectedId, people, rows, isLoading, error, refresh } = useTargetHistory(
  () => Number(route.params.id),
  () => athlete.value?.athlete_id ?? null,
)

defineExpose({ refresh })
</script>

<template>
  <AppCard v-if="options.length" title="History">
    <template v-if="options.length > 1" #actions>
      <SegmentedControl
        :model-value="selectedId ?? 0"
        @update:model-value="selectedId = $event"
        :options="options"
        label="Target"
        stretch
      />
    </template>

    <AppAlert v-if="error" tone="error">{{ error }}</AppAlert>
    <SportLoader v-else-if="isLoading && !rows.length" :size="36" class="py-6" />
    <EmptyState v-else-if="!rows.length" title="No weeks yet" hint="The first week shows up here as it starts." />

    <!-- Scrolls sideways only in a group too big for the screen; the week column stays put. -->
    <div v-else class="-mx-4 overflow-x-auto sm:-mx-5">
      <table class="w-full border-separate border-spacing-0 text-sm">
        <thead>
          <tr>
            <th
              scope="col"
              class="sticky left-0 bg-surface py-2 pl-4 pr-3 text-left text-2xs font-medium uppercase tracking-wide text-ink-subtle sm:pl-5"
            >
              Week
            </th>
            <th
              v-for="person in people"
              :key="person.athleteId"
              scope="col"
              class="max-w-20 truncate px-2 py-2 text-center text-2xs font-medium uppercase tracking-wide text-ink-subtle last:pr-4 sm:last:pr-5"
            >
              {{ person.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.key">
            <th
              scope="row"
              :class="[
                'sticky left-0 whitespace-nowrap border-t border-line bg-surface py-3 pl-4 pr-3 text-left font-medium sm:pl-5',
                row.isCurrent ? 'text-ink' : 'text-ink-muted',
              ]"
            >
              {{ row.label }}
            </th>
            <td
              v-for="cell in row.cells"
              :key="cell.athleteId"
              :class="[
                'border-t border-line px-2 py-3 text-center tabular-nums last:pr-4 sm:last:pr-5',
                cell.isComplete
                  ? 'font-semibold text-accent-ink'
                  : cell.completed
                    ? 'text-ink'
                    : 'text-ink-subtle',
              ]"
              :aria-label="`${cell.completed} of ${cell.count}${cell.isComplete ? ', target hit' : ''}`"
            >
              {{ cell.completed }}/{{ cell.count }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </AppCard>
</template>
