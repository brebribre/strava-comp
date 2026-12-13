import { computed, ref, watch } from 'vue'

import { useGroupApi } from '@/api/useGroupApi'
import { ApiError } from '@/api/request'
import { useFormat } from '@/hooks/useFormat'
import type { ReportMember, TargetReport } from '@/types/api'

/**
 * How long a finished target's report leads the summary page. After that it steps down to
 * the "Past targets" list, so a new target isn't sat under last year's result for months.
 */
const FEATURED_DAYS = 21
const MAX_MISSED_LISTED = 3

export type CellState = 'hit' | 'partial' | 'none'

export interface ReportCell {
  key: string
  state: CellState
  label: string
}

export interface ReportMemberView {
  athleteId: number
  name: string
  rank: number
  score: string
  percent: number
  cells: ReportCell[]
  lines: string[]
  isMe: boolean
}

export interface ReportView {
  id: number
  window: string
  terms: string
  groupPercent: number
  periodWord: string
  members: ReportMemberView[]
}

function plural(word: string, n: number): string {
  return n === 1 ? word : `${word}s`
}

/** A YYYY-MM-DD calendar date, never shifted by the viewer's timezone. */
function day(isoDate: string): string {
  return new Date(`${isoDate.slice(0, 10)}T00:00:00Z`).toLocaleDateString(undefined, {
    timeZone: 'UTC',
    month: 'short',
    day: 'numeric',
  })
}

function sportName(sportType: string): string {
  return sportType.replace(/(?<=[a-z])(?=[A-Z])/g, ' ')
}

/** The finished targets of a group, shaped for display. */
export function useTargetReports(groupId: () => number, myAthleteId: () => number | undefined) {
  const api = useGroupApi()
  const { duration, utcDate } = useFormat()

  const reports = ref<TargetReport[]>([])
  const isLoading = ref(false)
  const error = ref<string | null>(null)

  async function refresh() {
    const id = groupId()
    if (!Number.isFinite(id)) return
    isLoading.value = true
    error.value = null
    try {
      reports.value = await api.reports(id)
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load the final reports'
    } finally {
      isLoading.value = false
    }
  }

  function hours(seconds: number): string {
    return seconds >= 10 * 3600 ? `${Math.round(seconds / 3600)} h` : duration(seconds)
  }

  function terms(report: TargetReport): string {
    const bars = Object.values(report.rules.sports)
      .map((rule) => rule.min_minutes)
      .filter((minutes): minutes is number => minutes !== null)
    const lowest = Math.min(report.rules.default_min_minutes, ...bars)
    const allSame = bars.every((minutes) => minutes === report.rules.default_min_minutes)
    return `${report.count} per ${report.period} · ${allSame ? '' : 'from '}${lowest} min`
  }

  function lines(member: ReportMember, period: string): string[] {
    const out = [
      `${member.sessions} ${plural('session', member.sessions)} · ${hours(member.seconds)} · ` +
        `best streak ${member.best_streak} ${plural(period, member.best_streak)}`,
    ]

    const total = member.sports.reduce((sum, share) => sum + share.seconds, 0) || 1
    out.push(
      member.sports.length
        ? member.sports
            .slice(0, 3)
            .map((share) => `${sportName(share.sport_type)} ${Math.round((share.seconds / total) * 100)}%`)
            .join(' · ')
        : 'No activities',
    )

    const parts: string[] = []
    if (member.best_period) {
      parts.push(`Best ${period}: ${member.best_period.count} (${day(member.best_period.start)})`)
    }
    if (!member.missed.length) parts.push(`Never missed a ${period}`)
    else if (member.missed.length <= MAX_MISSED_LISTED)
      parts.push(`Missed ${member.missed.map(day).join(', ')}`)
    else parts.push(`Missed ${member.missed.length} ${plural(period, member.missed.length)}`)
    out.push(parts.join(' · '))
    return out
  }

  function toView(report: TargetReport): ReportView {
    const period = report.period
    return {
      id: report.id,
      window: `${utcDate(report.starts_at)} – ${utcDate(report.until)}`,
      terms: terms(report),
      groupPercent: Math.round(report.group_hit_rate * 100),
      periodWord: `${period}s`,
      members: report.members.map((member) => ({
        athleteId: member.athlete_id,
        name: member.name,
        rank: member.rank,
        score: `${member.periods_hit}/${member.periods_in_scope} ${plural(period, member.periods_in_scope)}`,
        percent: Math.round(member.hit_rate * 100),
        cells: member.periods.map((item) => ({
          key: item.start,
          state: item.hit ? 'hit' : item.count ? 'partial' : 'none',
          label: `${day(item.start)}: ${item.count}`,
        })),
        lines: lines(member, period),
        isMe: member.athlete_id === myAthleteId(),
      })),
    }
  }

  const views = computed(() => reports.value.map(toView))

  /** The newest report, while it is recent enough to lead the page. */
  const featured = computed<ReportView | null>(() => {
    const newest = reports.value[0]
    if (!newest) return null
    const age = Date.now() - new Date(newest.created_at).getTime()
    return age <= FEATURED_DAYS * 86_400_000 ? views.value[0]! : null
  })

  /** Everything not featured, newest first. */
  const past = computed<ReportView[]>(() => (featured.value ? views.value.slice(1) : views.value))

  watch([groupId, myAthleteId], refresh, { immediate: true })

  return { featured, past, isLoading, error, refresh }
}
