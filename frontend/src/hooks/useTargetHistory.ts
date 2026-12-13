import { computed, ref, watch } from 'vue'

import { useGroupApi } from '@/api/useGroupApi'
import { ApiError } from '@/api/request'
import { useFormat } from '@/hooks/useFormat'
import { useTargetTerms } from '@/hooks/useTargetTerms'
import { useLearningStore } from '@/stores/useLearningStore'
import type { Target, TargetHistory } from '@/types/api'

/** How many weeks back the table goes. */
const WEEKS = 12

export interface HistoryPerson {
  athleteId: number
  label: string
}

export interface HistoryCell {
  athleteId: number
  completed: number
  count: number
  isComplete: boolean
}

export interface HistoryRow {
  key: string
  label: string
  isCurrent: boolean
  cells: HistoryCell[]
}

/**
 * Week by week, how everyone did against one of the group's running targets: a row per
 * week, a column per person, "2/3" in each cell. You come first, then everyone else in
 * the order they joined. Weeks before the target started are left out, since they are not
 * misses.
 */
export function useTargetHistory(groupId: () => number, myAthleteId: () => number | null) {
  const api = useGroupApi()
  const learning = useLearningStore()
  const { firstName } = useFormat()
  const { targetLabel } = useTargetTerms()

  const targets = ref<Target[]>([])
  const selectedId = ref<number | null>(null)
  const history = ref<TargetHistory | null>(null)
  const isLoading = ref(false)
  const error = ref<string | null>(null)

  /** Running targets only: an ended one has its final report, an upcoming one no weeks yet. */
  function isRunning(target: Target, now: number): boolean {
    return new Date(target.starts_at).getTime() <= now && new Date(target.until).getTime() + 86_400_000 > now
  }

  async function loadTargets() {
    const id = groupId()
    if (!Number.isFinite(id)) return
    error.value = null
    try {
      const now = Date.now()
      targets.value = (await api.targets(id)).filter((target) => isRunning(target, now))
      if (!targets.value.some((target) => target.id === selectedId.value)) {
        selectedId.value = targets.value[0]?.id ?? null
      }
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load the targets'
    }
  }

  async function loadHistory() {
    const targetId = selectedId.value
    if (targetId === null) {
      history.value = null
      return
    }
    isLoading.value = true
    error.value = null
    try {
      history.value = await api.targetHistory(groupId(), targetId, WEEKS)
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load the history'
    } finally {
      isLoading.value = false
    }
  }

  const options = computed(() =>
    targets.value.map((target) => ({ value: target.id, label: targetLabel(target.kind, target.name) })),
  )

  const people = computed<HistoryPerson[]>(() => {
    const members = history.value?.weeks[0]?.members ?? []
    const me = myAthleteId()
    const ordered = [
      ...members.filter((member) => member.athlete_id === me),
      ...members.filter((member) => member.athlete_id !== me),
    ]
    return ordered.map((member) => ({
      athleteId: member.athlete_id,
      label: member.athlete_id === me ? 'You' : firstName(member.name),
    }))
  })

  /** A week's Monday, read as the calendar date it is rather than an instant. */
  function weekLabel(iso: string): string {
    return new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString(undefined, {
      timeZone: 'UTC',
      month: 'short',
      day: 'numeric',
    })
  }

  const rows = computed<HistoryRow[]>(() =>
    (history.value?.weeks ?? [])
      .filter((week) => week.in_scope)
      .map((week) => ({
        key: week.week_start,
        label: week.is_current ? 'This week' : weekLabel(week.week_start),
        isCurrent: week.is_current,
        cells: people.value.map((person) => {
          const member = week.members.find((m) => m.athlete_id === person.athleteId)
          return {
            athleteId: person.athleteId,
            completed: member?.completed ?? 0,
            count: week.target_count,
            isComplete: member?.is_complete ?? false,
          }
        }),
      })),
  )

  watch(groupId, loadTargets, { immediate: true })
  watch(selectedId, loadHistory)
  // A new learning post changes this week's row.
  watch(() => learning.revision, loadHistory)

  return { options, selectedId, people, rows, isLoading, error, refresh: loadHistory }
}
