import { ref, watch } from 'vue'

import { useGroupApi } from '@/api/useGroupApi'
import { ApiError } from '@/api/request'
import { usePolyline } from '@/hooks/usePolyline'
import { useLearningStore } from '@/stores/useLearningStore'
import type { FeedItem, GroupFeed, GroupFeedItem, LearningFeedItem } from '@/types/api'

const PAGE_SIZE = 20

/** An activity plus its prepared visual, so the container never touches geometry. */
export interface ActivityEntry {
  kind: 'activity'
  key: string
  item: FeedItem
  routePath: string | null
}

/** A learning post, and whether the viewer wrote it (and so may edit it). */
export interface LearningEntry {
  kind: 'learning'
  key: string
  item: LearningFeedItem
  isMine: boolean
}

export type FeedEntry = ActivityEntry | LearningEntry

export interface FeedDay {
  label: string
  entries: FeedEntry[]
}

/**
 * The group's shared timeline, paginated by cursor.
 *
 * Items are grouped into days here rather than in the container, so the template stays a
 * plain v-for over a prepared structure.
 */
export function useGroupFeed(groupId: () => number, myAthleteId: () => number | undefined) {
  const api = useGroupApi()
  const learning = useLearningStore()
  const { toSvgPath } = usePolyline()

  const feed = ref<GroupFeed | null>(null)
  const items = ref<GroupFeedItem[]>([])
  const days = ref<FeedDay[]>([])
  const isLoading = ref(false)
  const isLoadingMore = ref(false)
  const hasMore = ref(false)
  const error = ref<string | null>(null)

  let cursor: string | null = null

  function dayLabel(iso: string): string {
    const date = new Date(iso)
    const today = new Date()
    const yesterday = new Date(today)
    yesterday.setDate(today.getDate() - 1)

    const sameDay = (a: Date, b: Date) => a.toDateString() === b.toDateString()
    if (sameDay(date, today)) return 'Today'
    if (sameDay(date, yesterday)) return 'Yesterday'
    return date.toLocaleDateString(undefined, { weekday: 'long', month: 'short', day: 'numeric' })
  }

  function regroup() {
    const buckets: FeedDay[] = []
    for (const item of items.value) {
      const entry: FeedEntry =
        item.kind === 'learning'
          ? { kind: 'learning', key: `post-${item.post_id}`, item, isMine: item.athlete_id === myAthleteId() }
          : {
              kind: 'activity',
              key: `activity-${item.activity_id}`,
              item,
              // Feed thumbnails are wider than tall; the detail page uses its own dimensions.
              routePath: toSvgPath(item.polyline, 640, 200, 8),
            }
      const label = dayLabel(item.start_date)
      const last = buckets.at(-1)
      if (last && last.label === label) last.entries.push(entry)
      else buckets.push({ label, entries: [entry] })
    }
    days.value = buckets
  }

  async function refresh(quiet = false) {
    const id = groupId()
    if (!Number.isFinite(id)) return
    // A reload after posting keeps the list on screen instead of flashing the loader.
    isLoading.value = !quiet
    error.value = null
    cursor = null
    try {
      const result = await api.feed(id, PAGE_SIZE)
      feed.value = result
      items.value = result.items
      cursor = result.next_before
      hasMore.value = result.next_before !== null
      regroup()
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load the feed'
      items.value = []
      days.value = []
      hasMore.value = false
    } finally {
      isLoading.value = false
    }
  }

  async function loadMore() {
    const id = groupId()
    if (!cursor || isLoadingMore.value) return
    isLoadingMore.value = true
    try {
      const result = await api.feed(id, PAGE_SIZE, cursor)
      items.value = [...items.value, ...result.items]
      cursor = result.next_before
      hasMore.value = result.next_before !== null
      regroup()
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load more'
    } finally {
      isLoadingMore.value = false
    }
  }

  watch(groupId, () => refresh(), { immediate: true })
  watch(() => learning.revision, () => refresh(true))

  return { feed, items, days, isLoading, isLoadingMore, hasMore, error, refresh, loadMore }
}
