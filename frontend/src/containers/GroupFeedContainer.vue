<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import LearningComposerContainer from '@/containers/LearningComposerContainer.vue'
import { useAuth } from '@/hooks/useAuth'
import { useFormat } from '@/hooks/useFormat'
import { useGroupFeed, type LearningEntry } from '@/hooks/useGroupFeed'
import { useLearningPost, type EditablePost } from '@/hooks/useLearningPost'
import AppAlert from '@/reusables/AppAlert.vue'
import AppAvatar from '@/reusables/AppAvatar.vue'
import AppButton from '@/reusables/AppButton.vue'
import AppCard from '@/reusables/AppCard.vue'
import SportLoader from '@/reusables/SportLoader.vue'
import EmptyState from '@/reusables/EmptyState.vue'
import RouteMap from '@/reusables/RouteMap.vue'
import SportIcon from '@/reusables/SportIcon.vue'
import StatRow from '@/reusables/StatRow.vue'
import IconLearning from '~icons/material-symbols/school-rounded'

const route = useRoute()
const router = useRouter()
const groupId = () => Number(route.params.id)

const { athlete } = useAuth()
const { days, isLoading, isLoadingMore, hasMore, error, loadMore } = useGroupFeed(
  groupId,
  () => athlete.value?.athlete_id,
)
const { remove, error: postError } = useLearningPost(groupId)

// The composer is open for a new post (null) or for editing one; closed is undefined.
const composing = ref<EditablePost | null | undefined>(undefined)

function editPost(entry: LearningEntry) {
  composing.value = { post_id: entry.item.post_id, topic: entry.item.topic, points: entry.item.points }
}

async function deletePost(entry: LearningEntry) {
  if (window.confirm(`Delete "${entry.item.topic}"? It will stop counting for this week.`)) {
    await remove(entry.item.post_id)
  }
}
const { km, duration, elevation, heartrate, time, initials, paceOrSpeed, exerciseSummary } =
  useFormat()

function openActivity(activityId: number) {
  router.push({ name: 'activity', params: { id: route.params.id, activityId } })
}

function statsFor(item: {
  sport_type: string | null
  distance: number
  moving_time: number
  total_elevation_gain: number
  average_heartrate: number | null
}) {
  const stats = [{ label: 'Time', value: duration(item.moving_time) }]
  if (item.distance > 0) {
    stats.unshift({ label: 'Distance', value: km(item.distance) })
    const rate = paceOrSpeed(item.sport_type, item.distance, item.moving_time)
    if (rate) stats.push(rate)
  }
  if (item.total_elevation_gain > 0) {
    stats.push({ label: 'Elevation', value: elevation(item.total_elevation_gain) })
  }
  if (item.average_heartrate !== null) {
    stats.push({ label: 'Avg HR', value: heartrate(item.average_heartrate) })
  }
  return stats
}
</script>

<template>
  <div class="mx-auto max-w-2xl space-y-4">
    <header class="flex sm:justify-end">
      <AppButton variant="secondary" class="w-full sm:w-auto" @click="composing = null">
        <IconLearning class="size-4" /> Share what you learned
      </AppButton>
    </header>

    <AppAlert v-if="error" tone="error">{{ error }}</AppAlert>
    <AppAlert v-else-if="postError" tone="error">{{ postError }}</AppAlert>

    <SportLoader v-if="isLoading" label="Loading feed…" class="py-12" />

    <EmptyState
      v-else-if="!days.length"
      title="Nothing here yet"
      hint="Activities and learning posts appear as soon as anyone in the group shares one."
    />

    <template v-else>
      <section v-for="day in days" :key="day.label" class="space-y-3">
        <h2 class="animate-rise pt-2 text-2xs font-semibold uppercase tracking-wider text-ink-subtle">
          {{ day.label }}
        </h2>

        <template v-for="entry in day.entries" :key="entry.key">
        <AppCard v-if="entry.kind === 'learning'" class="animate-rise">
          <article class="flex gap-3">
            <AppAvatar
              :initials="initials(entry.item.athlete_name)"
              :color-seed="entry.item.athlete_id"
            />
            <div class="min-w-0 flex-1">
              <header class="flex items-baseline justify-between gap-2">
                <p class="truncate text-sm font-semibold text-ink">
                  {{ entry.item.athlete_name }}
                </p>
                <time class="shrink-0 text-xs text-ink-subtle">
                  {{ time(entry.item.start_date) }}<template v-if="entry.item.edited"> · edited</template>
                </time>
              </header>

              <p class="mt-0.5 flex items-start gap-1.5 text-sm font-medium text-ink">
                <IconLearning class="mt-0.5 size-4 shrink-0 text-accent-ink" aria-label="Learning" />
                <span class="min-w-0 break-words">{{ entry.item.topic }}</span>
              </p>

              <ul class="mt-2 space-y-1.5 text-sm text-ink-muted">
                <li v-for="(point, index) in entry.item.points" :key="index" class="flex gap-2">
                  <span class="shrink-0 text-ink-subtle">•</span>
                  <span class="min-w-0 whitespace-pre-line break-words">{{ point }}</span>
                </li>
              </ul>

              <div v-if="entry.isMine" class="mt-2 -ml-4 flex gap-2 lg:-ml-3.5 lg:gap-1">
                <AppButton variant="ghost" @click="editPost(entry)">Edit</AppButton>
                <AppButton variant="ghost" @click="deletePost(entry)">Delete</AppButton>
              </div>
            </div>
          </article>
        </AppCard>

        <AppCard
          v-else
          interactive
          class="animate-rise"
          @click="openActivity(entry.item.activity_id)"
        >
          <article class="flex gap-3">
            <AppAvatar
              :initials="initials(entry.item.athlete_name)"
              :color-seed="entry.item.athlete_id"
            />
            <div class="min-w-0 flex-1">
              <header class="flex items-baseline justify-between gap-2">
                <p class="truncate text-sm font-semibold text-ink">
                  {{ entry.item.athlete_name }}
                </p>
                <time class="shrink-0 text-xs text-ink-subtle">{{
                  time(entry.item.start_date)
                }}</time>
              </header>

              <p class="mt-0.5 truncate text-sm text-ink">
                {{ entry.item.name ?? 'Untitled activity' }}
                <span
                  v-if="entry.item.sport_type"
                  class="ml-1 inline-flex items-center gap-1 rounded-sm border border-line px-1.5 py-0.5 align-middle text-2xs text-ink-muted"
                >
                  <SportIcon :sport="entry.item.sport_type" :size="13" class="text-accent-ink" />
                  {{ entry.item.sport_type }}
                </span>
              </p>

              <StatRow class="mt-3" :stats="statsFor(entry.item)" />

              <!-- Gym sessions carry their lifts; the card names them and the activity
                   page has the sets. -->
              <p v-if="entry.item.exercises.length" class="mt-2 truncate text-xs text-ink-muted">
                {{ exerciseSummary(entry.item.exercises) }}
              </p>
            </div>
          </article>

          <!-- Photo when Strava has one, otherwise the GPS trace. Indoor activities have
               neither, so the card simply stays compact. -->
          <img
            v-if="entry.item.photo_url"
            :src="entry.item.photo_url"
            alt=""
            class="mt-4 max-h-64 w-full rounded-lg object-cover"
          />
          <RouteMap
            v-else-if="entry.routePath"
            :path="entry.routePath"
            :width="640"
            :height="200"
            class="mt-4 h-40"
          />
        </AppCard>
        </template>
      </section>

      <div v-if="hasMore" class="pt-2 text-center">
        <AppButton variant="secondary" :loading="isLoadingMore" @click="loadMore">
          Load older posts
        </AppButton>
      </div>
    </template>
  </div>

  <LearningComposerContainer
    v-if="composing !== undefined"
    :post="composing ?? undefined"
    @close="composing = undefined"
  />
</template>
