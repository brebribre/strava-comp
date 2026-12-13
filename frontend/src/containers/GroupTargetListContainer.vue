<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'

import { useTargetList, type TargetState } from '@/hooks/useTargetList'
import AppAlert from '@/reusables/AppAlert.vue'
import AppButton from '@/reusables/AppButton.vue'
import AppCard from '@/reusables/AppCard.vue'
import EmptyState from '@/reusables/EmptyState.vue'
import SportLoader from '@/reusables/SportLoader.vue'
import IconLearning from '~icons/material-symbols/school-rounded'
import IconTraining from '~icons/material-symbols/exercise-rounded'
import IconChevron from '~icons/material-symbols/chevron-right-rounded'

/** The group's targets, each opening its editor, and the two ways to add one. */
const route = useRoute()
const router = useRouter()
const { rows, isLoading, error } = useTargetList(() => Number(route.params.id))

const stateLabel: Record<TargetState, string> = {
  running: 'Running',
  upcoming: 'Upcoming',
  ended: 'Ended',
}

function open(targetId: number) {
  router.push({ name: 'group-settings-target-edit', params: { id: route.params.id, targetId } })
}

function add(kind: 'training' | 'learning') {
  router.push({ name: 'group-settings-target-new', params: { id: route.params.id, kind } })
}
</script>

<template>
  <div class="max-w-2xl space-y-4">
    <AppAlert v-if="error" tone="error">{{ error }}</AppAlert>

    <AppCard title="Targets">
      <SportLoader v-if="isLoading" :size="36" class="py-6" />
      <EmptyState
        v-else-if="!rows.length"
        title="No targets yet"
        hint="Set how often everyone trains, or how often everyone shares something they learned."
      />
      <ul v-else class="divide-y divide-line">
        <li v-for="row in rows" :key="row.id">
          <button
            type="button"
            class="flex min-h-14 w-full items-center gap-3 py-3 text-left"
            @click="open(row.id)"
          >
            <IconLearning v-if="row.kind === 'learning'" class="size-5 shrink-0 text-ink-muted" />
            <IconTraining v-else class="size-5 shrink-0 text-ink-muted" />
            <span class="min-w-0 flex-1">
              <span class="block truncate text-sm font-medium text-ink">{{ row.title }}</span>
              <!-- Terms and dates on their own lines on a phone, where one line cut the dates off. -->
              <span class="block text-xs text-ink-muted sm:truncate">
                {{ row.terms }}<span class="hidden sm:inline"> · </span>
                <span class="block sm:inline">{{ row.window }}</span>
              </span>
            </span>
            <span
              class="shrink-0 text-xs"
              :class="row.state === 'running' ? 'text-accent-ink' : 'text-ink-subtle'"
            >
              {{ stateLabel[row.state] }}
            </span>
            <IconChevron class="size-5 shrink-0 text-ink-subtle" />
          </button>
        </li>
      </ul>
    </AppCard>

    <div class="grid gap-2 sm:flex sm:flex-wrap">
      <AppButton variant="secondary" @click="add('training')">
        <IconTraining class="size-4" /> Add training target
      </AppButton>
      <AppButton variant="secondary" @click="add('learning')">
        <IconLearning class="size-4" /> Add learning target
      </AppButton>
    </div>
  </div>
</template>
