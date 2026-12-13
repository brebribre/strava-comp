<script setup lang="ts">
import { useTemplateRef } from 'vue'
import { useRoute } from 'vue-router'

import { useActivitySync } from '@/hooks/useActivitySync'
import { useFormat } from '@/hooks/useFormat'
import { useGroupSummary, WINDOW_OPTIONS } from '@/hooks/useGroupSummary'
import AppAlert from '@/reusables/AppAlert.vue'
import AppButton from '@/reusables/AppButton.vue'
import AppCard from '@/reusables/AppCard.vue'
import SportLoader from '@/reusables/SportLoader.vue'
import SegmentedControl from '@/reusables/SegmentedControl.vue'
import SportIcon from '@/reusables/SportIcon.vue'
import DataTable, { type Column } from '@/reusables/DataTable.vue'
import EmptyState from '@/reusables/EmptyState.vue'
import TargetHeroContainer from '@/containers/TargetHeroContainer.vue'
import GroupOthersContainer from '@/containers/GroupOthersContainer.vue'
import TargetHistoryContainer from '@/containers/TargetHistoryContainer.vue'
import TargetReportsContainer from '@/containers/TargetReportsContainer.vue'

const route = useRoute()
const groupId = () => Number(route.params.id)

const { members, days, isLoading, error, refresh } = useGroupSummary(groupId)
const history = useTemplateRef<{ refresh: () => Promise<void> }>('history')
const { sync, isSyncing, lastResult } = useActivitySync()
const { km, duration, elevation, heartrate } = useFormat()

const windowOptions = WINDOW_OPTIONS.map((option) => ({ value: option, label: `${option} days` }))

const columns: Column[] = [
  { key: 'name', label: 'Athlete' },
  { key: 'activity_count', label: 'Activities', align: 'right' },
  { key: 'total_distance', label: 'Distance', align: 'right' },
  { key: 'total_moving_time', label: 'Moving time', align: 'right' },
  { key: 'total_elevation_gain', label: 'Elevation', align: 'right' },
  { key: 'avg_heartrate', label: 'Avg HR', align: 'right' },
]

async function handleSync() {
  if (await sync(days.value)) {
    await refresh()
    await history.value?.refresh()
  }
}
</script>

<template>
  <div class="mx-auto max-w-5xl space-y-6">
    <header class="flex items-center gap-2 sm:justify-end">
      <SegmentedControl v-model="days" :options="windowOptions" label="Time window" stretch class="min-w-0" />
      <AppButton variant="secondary" class="shrink-0" :loading="isSyncing" @click="handleSync">Sync</AppButton>
    </header>

    <!-- A target that just finished leads, for a few weeks; then the current target. -->
    <TargetReportsContainer show="featured" />
    <TargetHeroContainer hide-when-unset />
    <GroupOthersContainer />

    <AppAlert v-if="error" tone="error">{{ error }}</AppAlert>
    <AppAlert v-else-if="lastResult" tone="success">{{ lastResult }}</AppAlert>

    <AppCard title="Totals">
      <SportLoader v-if="isLoading" :size="36" class="py-6" />
      <EmptyState
        v-else-if="!members.length"
        title="No members yet"
        hint="Share this group's invite code to get your people in."
      />
      <DataTable v-else :columns="columns" :rows="members" row-key="athlete_id" stack>
        <template #name="{ row }">
          <span class="font-medium">{{ row.name }}</span>
          <!-- Icons instead of a comma list: it reads at a glance and survives four sports
               without wrapping the cell. -->
          <span v-if="row.by_sport.length" class="ml-2 inline-flex items-center gap-1">
            <SportIcon
              v-for="sport in row.by_sport"
              :key="sport.sport_type"
              :sport="sport.sport_type"
              :size="14"
              class="text-ink-subtle"
            />
          </span>
        </template>
        <template #total_distance="{ row }">{{ km(row.total_distance) }}</template>
        <template #total_moving_time="{ row }">{{ duration(row.total_moving_time) }}</template>
        <template #total_elevation_gain="{ row }">{{ elevation(row.total_elevation_gain) }}</template>
        <template #avg_heartrate="{ row }">{{ heartrate(row.avg_heartrate) }}</template>
      </DataTable>
    </AppCard>

    <!-- Week by week against each running target: who did what, as "2/3" per person. -->
    <TargetHistoryContainer ref="history" />

    <TargetReportsContainer show="past" />
  </div>
</template>
