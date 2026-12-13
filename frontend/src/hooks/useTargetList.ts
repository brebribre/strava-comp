import { computed, ref, watch } from 'vue'

import { useGroupApi } from '@/api/useGroupApi'
import { ApiError } from '@/api/request'
import { useFormat } from '@/hooks/useFormat'
import { useTargetTerms } from '@/hooks/useTargetTerms'
import type { Target, TargetKind } from '@/types/api'

export type TargetState = 'running' | 'upcoming' | 'ended'

export interface TargetRow {
  id: number
  kind: TargetKind
  title: string
  terms: string
  window: string
  state: TargetState
}

/** Every target of the group, for the settings list: running first, then upcoming, then ended. */
export function useTargetList(groupId: () => number) {
  const api = useGroupApi()
  const { utcDate } = useFormat()
  const { targetLabel, shortTerms } = useTargetTerms()

  const targets = ref<Target[]>([])
  const isLoading = ref(false)
  const error = ref<string | null>(null)

  async function refresh() {
    const id = groupId()
    if (!Number.isFinite(id)) return
    isLoading.value = true
    error.value = null
    try {
      targets.value = await api.targets(id)
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load the targets'
    } finally {
      isLoading.value = false
    }
  }

  function state(target: Target, now: number): TargetState {
    if (new Date(target.until).getTime() < now) return 'ended'
    if (new Date(target.starts_at).getTime() > now) return 'upcoming'
    return 'running'
  }

  const order: Record<TargetState, number> = { running: 0, upcoming: 1, ended: 2 }

  const rows = computed<TargetRow[]>(() => {
    const now = Date.now()
    return targets.value
      .map((target) => ({
        id: target.id,
        kind: target.kind,
        title: targetLabel(target.kind, target.name),
        terms: shortTerms(target.kind, target.count, target.period, target.rules),
        window: `${utcDate(target.starts_at)} – ${utcDate(target.until)}`,
        state: state(target, now),
      }))
      .sort((a, b) => order[a.state] - order[b.state])
  })

  watch(groupId, refresh, { immediate: true })

  return { rows, isLoading, error, refresh }
}
