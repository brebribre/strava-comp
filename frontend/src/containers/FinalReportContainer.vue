<script setup lang="ts">
import type { ReportView } from '@/hooks/useTargetReports'
import { useFormat } from '@/hooks/useFormat'
import AppAvatar from '@/reusables/AppAvatar.vue'

/**
 * One finished target's report: the group's pooled hit rate, then everyone ranked, each
 * with a strip of their weeks. Shaping happens in useTargetReports; this is markup only.
 */
defineProps<{ report: ReportView }>()

const { initials } = useFormat()
</script>

<template>
  <div>
    <div class="flex items-baseline gap-3">
      <span class="text-5xl font-bold tracking-tight tabular-nums text-ink">
        {{ report.groupPercent }}%
      </span>
      <span class="text-sm text-ink-muted">of {{ report.periodWord }} hit, together</span>
    </div>
    <p class="mt-1 text-sm text-ink-subtle">{{ report.window }} · {{ report.terms }}</p>

    <ol class="mt-5 divide-y divide-line">
      <li v-for="member in report.members" :key="member.athleteId" class="py-4 first:pt-0 last:pb-0">
        <div class="flex items-center gap-3">
          <span class="w-4 shrink-0 text-sm font-semibold tabular-nums text-ink-subtle">
            {{ member.rank }}
          </span>
          <AppAvatar :initials="initials(member.name)" :color-seed="member.athleteId" />
          <p class="min-w-0 flex-1 truncate text-sm font-medium text-ink">
            {{ member.name }}
            <span v-if="member.isMe" class="ml-1 text-xs font-normal text-ink-subtle">you</span>
          </p>
          <span class="shrink-0 text-sm font-semibold tabular-nums text-ink">{{ member.score }}</span>
        </div>

        <!-- One cell per week: solid for a hit, dim for a try that fell short, empty for none. -->
        <div class="mt-3 flex gap-1" role="img" :aria-label="`${member.name}: ${member.score}`">
          <span
            v-for="cell in member.cells"
            :key="cell.key"
            :title="cell.label"
            class="h-2.5 min-w-0 flex-1 rounded-sm"
            :class="{
              'bg-accent': cell.state === 'hit',
              'bg-ink-subtle/60': cell.state === 'partial',
              'bg-line': cell.state === 'none',
            }"
          />
        </div>

        <p
          v-for="(line, index) in member.lines"
          :key="index"
          class="text-xs text-ink-muted"
          :class="index === 0 ? 'mt-3' : 'mt-1'"
        >
          {{ line }}
        </p>
      </li>
    </ol>
  </div>
</template>
