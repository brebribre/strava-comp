import { computed, ref, watch } from 'vue'

import { useGroupApi } from '@/api/useGroupApi'
import { ApiError } from '@/api/request'
import { useFormat } from '@/hooks/useFormat'
import { useTargetTerms } from '@/hooks/useTargetTerms'
import { useLearningStore } from '@/stores/useLearningStore'
import type { MemberProgress, TargetKind, TargetProgress } from '@/types/api'

/** One current target, shaped for its progress card. */
export interface TargetCardView {
  id: number
  kind: TargetKind
  title: string
  count: number
  me: MemberProgress | null
  headline: string
  periodLabel: string
  /** "2 exercises per week · Aug 24 – Dec 31" */
  terms: string
  /** The line under the terms: time left, not started yet, or the report on its way. */
  status: string
  isExpired: boolean
}

export interface OthersCell {
  targetId: number
  label: string
  completed: number
  count: number
  isComplete: boolean
}

export interface OthersRow {
  athleteId: number
  name: string
  cells: OthersCell[]
}

/**
 * The group's current targets — running or just ended — with "me" split out for the cards
 * and everyone else lined up per target for the Others list. A target that hasn't started
 * yet is left out of both: it has nothing to show, and only crowds the page until it does.
 * It is still listed, and editable, under Settings → Targets.
 */
export function useGroupTargets(groupId: () => number, myAthleteId: () => number | undefined) {
  const api = useGroupApi()
  const learning = useLearningStore()
  const { utcDate } = useFormat()
  const { targetLabel, unitCount, periodLabel, plural } = useTargetTerms()

  const progress = ref<TargetProgress[]>([])
  const isLoading = ref(false)
  const error = ref<string | null>(null)

  async function refresh() {
    const id = groupId()
    if (!Number.isFinite(id)) return
    // Only the first load shows a spinner; a refresh after posting swaps the numbers in place.
    isLoading.value = !progress.value.length
    error.value = null
    try {
      progress.value = await api.targetsProgress(id)
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load the targets'
    } finally {
      isLoading.value = false
    }
  }

  /** What the group page shows: everything current except targets yet to start. */
  const shown = computed(() => progress.value.filter((item) => !item.is_pending))

  function headline(item: TargetProgress, me: MemberProgress | null): string {
    if (!me) return ''
    const when = periodLabel(item.target.period)
    if (item.is_expired) return 'This target has ended'
    if (item.is_pending) return 'This target has not started yet'
    if (me.is_complete) return `Target hit ${when}`
    return `${me.remaining} more to go ${when}`
  }

  function status(item: TargetProgress): string {
    if (item.is_expired) return 'The final report is posted a day after the end date.'
    if (item.is_pending) return `Starts ${utcDate(item.target.starts_at)} — nothing counts until then.`
    const days = item.days_left_in_period
    const periods = item.periods_remaining
    return (
      `${days} ${plural('day', days)} left in this ${item.target.period} · ` +
      `${periods} ${plural(item.target.period, periods)} remaining`
    )
  }

  const cards = computed<TargetCardView[]>(() =>
    shown.value.map((item) => {
      const me = item.members.find((member) => member.athlete_id === myAthleteId()) ?? null
      const target = item.target
      return {
        id: target.id,
        kind: target.kind,
        title: targetLabel(target.kind, target.name),
        count: target.count,
        me,
        headline: headline(item, me),
        periodLabel: periodLabel(target.period),
        terms:
          `${unitCount(target.kind, target.count)} per ${target.period}` +
          (target.kind === 'learning'
            ? ` · ${target.rules.min_points}+ ${plural('point', target.rules.min_points)} each`
            : '') +
          ` · ${utcDate(target.starts_at)} – ${utcDate(target.until)}`,
        status: status(item),
        isExpired: item.is_expired,
      }
    }),
  )

  /** Everyone but me, with one cell per current target, in the first target's order. */
  const others = computed<OthersRow[]>(() => {
    const [first] = shown.value
    if (!first) return []
    return first.members
      .filter((member) => member.athlete_id !== myAthleteId())
      .map((member) => ({
        athleteId: member.athlete_id,
        name: member.name,
        cells: shown.value.map((item) => {
          const theirs = item.members.find((other) => other.athlete_id === member.athlete_id)
          return {
            targetId: item.target.id,
            label: targetLabel(item.target.kind, item.target.name),
            completed: theirs?.completed ?? 0,
            count: item.target.count,
            isComplete: theirs?.is_complete ?? false,
          }
        }),
      }))
  })

  /** The Others list needs a period word only when every target shares one. */
  const sharedPeriodLabel = computed(() => {
    const periods = new Set(shown.value.map((item) => item.target.period))
    const [only] = [...periods]
    return periods.size === 1 && only ? periodLabel(only) : ''
  })

  const hasTargets = computed(() => shown.value.length > 0)

  watch([groupId, myAthleteId], refresh, { immediate: true })
  watch(() => learning.revision, refresh)

  return { cards, others, hasTargets, sharedPeriodLabel, isLoading, error, refresh }
}
