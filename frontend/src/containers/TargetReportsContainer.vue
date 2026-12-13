<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'

import FinalReportContainer from '@/containers/FinalReportContainer.vue'
import { useAuth } from '@/hooks/useAuth'
import { useTargetReports } from '@/hooks/useTargetReports'
import AppCard from '@/reusables/AppCard.vue'
import IconExpand from '~icons/material-symbols/expand-more-rounded'

/**
 * Finished targets on the summary page, in one of two places:
 *
 * - `featured`: reports made in the last few weeks, above the current targets — the
 *   moment everyone opens the group to see how it went. Two targets can end together.
 * - `past`: every other report, collapsed at the bottom of the page, to come back to.
 *
 * Both render nothing when there is nothing to show, so a group that has never finished a
 * target sees no trace of either.
 */
withDefaults(defineProps<{ show?: 'featured' | 'past' }>(), { show: 'featured' })

const route = useRoute()
const { athlete } = useAuth()
const { featured, past } = useTargetReports(
  () => Number(route.params.id),
  () => athlete.value?.athlete_id,
)

const openId = ref<number | null>(null)

function toggle(id: number) {
  openId.value = openId.value === id ? null : id
}
</script>

<template>
  <template v-if="show === 'featured'">
    <AppCard
      v-for="report in featured"
      :key="report.id"
      :title="`Final report · ${report.title}`"
      class="animate-rise"
    >
      <FinalReportContainer :report="report" />
    </AppCard>
  </template>

  <AppCard v-else-if="show === 'past' && past.length" title="Past targets">
    <ul class="divide-y divide-line">
      <li v-for="report in past" :key="report.id" class="py-3 first:pt-0 last:pb-0">
        <button
          type="button"
          class="flex w-full items-center gap-3 text-left"
          :aria-expanded="openId === report.id"
          @click="toggle(report.id)"
        >
          <span class="min-w-0 flex-1">
            <span class="block truncate text-sm font-medium text-ink">
              {{ report.title }} · {{ report.window }}
            </span>
            <span class="block text-xs text-ink-muted">
              {{ report.terms }} · {{ report.groupPercent }}% hit together
            </span>
          </span>
          <IconExpand
            class="size-5 shrink-0 text-ink-subtle transition-transform"
            :class="openId === report.id ? 'rotate-180' : ''"
          />
        </button>
        <FinalReportContainer v-if="openId === report.id" :report="report" class="mt-4" />
      </li>
    </ul>
  </AppCard>
</template>
