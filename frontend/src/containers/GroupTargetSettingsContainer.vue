<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useTargetForm } from '@/hooks/useTargetForm'
import AppAlert from '@/reusables/AppAlert.vue'
import AppButton from '@/reusables/AppButton.vue'
import AppCard from '@/reusables/AppCard.vue'
import AppInput from '@/reusables/AppInput.vue'
import SegmentedControl from '@/reusables/SegmentedControl.vue'
import SportLoader from '@/reusables/SportLoader.vue'
import IconBack from '~icons/material-symbols/arrow-back-rounded'

/** One target's editor: a new one of the kind in the URL, or an existing one by id. */
const route = useRoute()
const router = useRouter()
const groupId = () => Number(route.params.id)
const targetId = () => (route.params.targetId ? Number(route.params.targetId) : null)
const kind = () => (route.params.kind === 'learning' ? 'learning' : 'training')

const { form, exists, isLoading, isSaving, saved, error, windowError, save, remove } =
  useTargetForm(groupId, targetId, kind)

const isLearning = computed(() => form.kind === 'learning')
const pointOptions = [1, 2, 3, 4, 5].map((value) => ({ value, label: String(value) }))


const periods = [
  { value: 'week', label: 'Week' },
  { value: 'month', label: 'Month' },
  { value: 'year', label: 'Year' },
] as const

function backToList() {
  router.push({ name: 'group-settings-target', params: { id: route.params.id } })
}

async function handleSave() {
  // Saving an existing target stays put: bouncing away would interrupt someone tuning the
  // rules. A new one moves to its own address, so a second save edits rather than adds.
  const target = await save()
  if (target && targetId() === null) {
    router.replace({ name: 'group-settings-target-edit', params: { id: route.params.id, targetId: target.id } })
  }
}

async function handleRemove() {
  const ended = new Date(`${form.until}T23:59:59Z`).getTime() < Date.now()
  const warning = ended
    ? 'Remove this target? Its final report stays.'
    : 'Remove this target? It is still running, so it will end without a final report.'
  if (window.confirm(warning) && (await remove())) backToList()
}
</script>

<template>
  <div class="max-w-2xl space-y-4">
    <AppButton variant="ghost" class="-ml-4 lg:-ml-3.5" @click="backToList">
      <IconBack class="size-4" /> All targets
    </AppButton>

    <AppAlert v-if="error" tone="error">{{ error }}</AppAlert>
    <AppAlert v-else-if="saved" tone="success">Target saved.</AppAlert>
    <SportLoader v-if="isLoading" :size="36" class="py-6" />

    <template v-else>
      <AppCard :title="isLearning ? 'Learning target' : 'Training target'">
        <div class="space-y-4">
          <p class="text-sm text-ink-muted">
            <template v-if="isLearning">
              Counts the learning posts each member shares in this group: a topic and the key
              points they took from it.
            </template>
            <template v-else>Counts the Strava activities each member records.</template>
          </p>

          <div class="max-w-xs">
            <AppInput
              v-model="form.name"
              label="Name (optional)"
              :placeholder="isLearning ? 'e.g. Reading' : 'e.g. Gym'"
            />
          </div>

          <div class="flex flex-wrap items-end gap-4">
            <label class="block">
              <span class="mb-1 block text-sm font-medium text-ink">
                {{ isLearning ? 'How many posts' : 'How many exercises' }}
              </span>
              <input
                v-model.number="form.count"
                type="number"
                min="1"
                max="100"
                class="field w-28"
              />
            </label>

            <div>
              <span class="mb-1 block text-sm font-medium text-ink">
                per
              </span>
              <SegmentedControl v-model="form.period" :options="periods" label="Period" />
            </div>
          </div>

          <div class="grid gap-4 sm:grid-cols-2">
            <label class="block">
              <span class="mb-1 block text-sm font-medium text-ink">
                From
              </span>
              <input
                v-model="form.startsAt"
                type="date"
                class="field w-full"
              />
              <span class="mt-1 block text-xs text-ink-muted">
                Weeks before this date don't count for or against anyone.
              </span>
            </label>

            <label class="block">
              <span class="mb-1 block text-sm font-medium text-ink">
                Until
              </span>
              <input
                v-model="form.until"
                type="date"
                class="field w-full"
              />
              <span class="mt-1 block text-xs text-ink-muted">
                The target stops applying after this date.
              </span>
            </label>
          </div>

          <p v-if="windowError" class="text-xs text-ink-muted">{{ windowError }}</p>
        </div>
      </AppCard>

      <AppCard v-if="isLearning" title="What counts as a learning post">
        <p class="mb-4 text-sm text-ink-muted">
          A post counts when it has at least this many key points. Shorter posts still show in
          the feed; they just don't count.
        </p>
        <SegmentedControl v-model="form.minPoints" :options="pointOptions" label="Minimum key points" stretch />
      </AppCard>

      <AppCard v-else title="What counts as an exercise">
        <p class="mb-4 text-sm text-ink-muted">
          An activity counts when it meets the rule for its sport. Where both time and distance
          are set, <strong>either one</strong> is enough.
        </p>

        <div class="space-y-3">
          <div
            v-for="row in form.sports"
            :key="row.sport"
            class="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg bg-raised p-3 sm:gap-3"
          >
            <label class="flex min-h-11 w-full items-center gap-3 sm:w-40 lg:min-h-0">
              <input
                v-model="row.enabled"
                type="checkbox"
                class="size-5 rounded border-line accent-(--color-accent) lg:size-4"
              />
              <span class="text-sm font-medium text-ink">
                {{ row.sport }}
              </span>
            </label>

            <label class="flex items-center gap-1.5 text-sm text-ink-muted sm:gap-2">
              at least
              <input
                v-model.number="row.minMinutes"
                type="number"
                min="1"
                :disabled="!row.enabled"
                class="field w-14 sm:w-20"
              />
              min
            </label>

            <label class="flex items-center gap-1.5 text-sm text-ink-muted sm:gap-2">
              or
              <input
                v-model.number="row.minDistanceKm"
                type="number"
                min="0"
                step="0.5"
                :disabled="!row.enabled"
                placeholder="—"
                class="field w-14 sm:w-20"
              />
              km
            </label>
          </div>

          <div class="rounded-lg border border-dashed border-line p-3">
            <label class="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
              <span class="w-full font-medium text-ink sm:w-40">Any other sport</span>
              at least
              <input
                v-model.number="form.defaultMinMinutes"
                type="number"
                min="1"
                class="field w-14 sm:w-20"
              />
              min
            </label>
          </div>
        </div>
      </AppCard>

      <div class="grid gap-2 sm:flex sm:items-center sm:gap-3">
        <AppButton :loading="isSaving" @click="handleSave">
          {{ exists ? 'Save target' : 'Create target' }}
        </AppButton>
        <AppButton v-if="exists" variant="ghost" :loading="isSaving" @click="handleRemove">
          Remove target
        </AppButton>
      </div>
    </template>
  </div>
</template>

<style scoped>
@reference "../style.css";

/* The raw number and date fields, sized like AppInput: 16px and 44px tall on a phone, so
   iOS doesn't zoom in on focus and a thumb can hit them. */
.field {
  @apply min-h-11 rounded-md border border-line bg-surface px-3 py-2 text-base text-ink outline-none transition-colors duration-(--duration-quick) placeholder:text-ink-subtle focus:border-ink disabled:opacity-40 lg:min-h-9 lg:text-sm;
}
</style>
