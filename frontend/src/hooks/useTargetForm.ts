import { computed, reactive, ref, watch } from 'vue'

import { useGroupApi } from '@/api/useGroupApi'
import { ApiError } from '@/api/request'
import type { Target, TargetKind, TargetPeriod, TargetWrite } from '@/types/api'

/** Sports offered by default in the editor. Others fall back to the default rule. */
export const KNOWN_SPORTS = ['Run', 'Ride', 'Tennis', 'WeightTraining', 'Swim', 'Walk'] as const

export interface SportRuleForm {
  sport: string
  enabled: boolean
  minMinutes: number | null
  minDistanceKm: number | null
}

function defaultSportRules(): SportRuleForm[] {
  return [
    { sport: 'Run', enabled: true, minMinutes: 20, minDistanceKm: 3 },
    { sport: 'Ride', enabled: false, minMinutes: 30, minDistanceKm: 10 },
    { sport: 'Tennis', enabled: true, minMinutes: 45, minDistanceKm: null },
    { sport: 'WeightTraining', enabled: true, minMinutes: 30, minDistanceKm: null },
    { sport: 'Swim', enabled: false, minMinutes: 20, minDistanceKm: null },
    { sport: 'Walk', enabled: false, minMinutes: 45, minDistanceKm: null },
  ]
}

/**
 * Owns the whole edit form for one target: loading, shaping, validating and saving.
 *
 * `targetId` null means a new target of `kind`; otherwise the target is loaded and its
 * own kind wins.
 */
export function useTargetForm(
  groupId: () => number,
  targetId: () => number | null,
  kind: () => TargetKind,
) {
  const api = useGroupApi()

  const form = reactive({
    kind: 'training' as TargetKind,
    name: '',
    count: 4,
    period: 'week' as TargetPeriod,
    startsAt: '',
    until: '',
    defaultMinMinutes: 30,
    sports: defaultSportRules(),
    minPoints: 3,
  })

  const exists = ref(false)
  const isLoading = ref(false)
  const isSaving = ref(false)
  const error = ref<string | null>(null)
  const saved = ref(false)

  function defaultUntil(): string {
    const date = new Date()
    date.setFullYear(date.getFullYear() + 1)
    return date.toISOString().slice(0, 10)
  }

  /** Monday of the current week — the target covers the period it is created in. */
  function defaultStartsAt(): string {
    const date = new Date()
    const isoWeekday = (date.getDay() + 6) % 7
    date.setDate(date.getDate() - isoWeekday)
    return date.toISOString().slice(0, 10)
  }

  /** Validation mirrors the backend: the window has to run forwards. */
  const windowError = computed(() =>
    form.startsAt && form.until && form.until <= form.startsAt
      ? 'The end date has to be after the start date'
      : null,
  )

  function resetToNew() {
    exists.value = false
    form.kind = kind()
    form.name = ''
    // A learning target is usually one post a week; training keeps its old default.
    form.count = form.kind === 'learning' ? 1 : 4
    form.period = 'week'
    form.startsAt = defaultStartsAt()
    form.until = defaultUntil()
    form.defaultMinMinutes = 30
    form.sports = defaultSportRules()
    form.minPoints = 3
  }

  // The target the form currently holds, so moving to the address of one just created
  // doesn't reload it and wipe the "saved" message.
  let loadedId: number | null = null

  function fill(target: Target) {
    loadedId = target.id
    exists.value = true
    form.kind = target.kind
    form.name = target.name ?? ''
    form.minPoints = target.rules.min_points ?? 3
    form.count = target.count
    form.period = target.period
    form.startsAt = target.starts_at.slice(0, 10)
    form.until = target.until.slice(0, 10)
    form.defaultMinMinutes = target.rules.default_min_minutes
    form.sports = defaultSportRules().map((row) => {
      const rule = target.rules.sports[row.sport]
      return rule
        ? {
            ...row,
            enabled: true,
            minMinutes: rule.min_minutes,
            minDistanceKm: rule.min_distance_km,
          }
        : { ...row, enabled: false }
    })
  }

  async function load() {
    const id = groupId()
    const tid = targetId()
    if (!Number.isFinite(id)) return
    if (tid !== null && tid === loadedId) return
    error.value = null
    saved.value = false
    if (tid === null) {
      loadedId = null
      resetToNew()
      return
    }
    isLoading.value = true
    try {
      fill(await api.target(id, tid))
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not load the target'
    } finally {
      isLoading.value = false
    }
  }

  function toPayload(): TargetWrite {
    const sports: TargetWrite['rules']['sports'] = {}
    for (const row of form.sports) {
      if (!row.enabled) continue
      sports[row.sport] = {
        min_minutes: row.minMinutes || null,
        min_distance_km: row.minDistanceKm || null,
      }
    }
    return {
      kind: form.kind,
      name: form.name.trim() || null,
      count: form.count,
      period: form.period,
      // Date inputs give bare dates: the target runs from the start of its first day
      // through the end of its last one.
      starts_at: new Date(`${form.startsAt}T00:00:00Z`).toISOString(),
      until: new Date(`${form.until}T23:59:59Z`).toISOString(),
      rules: { default_min_minutes: form.defaultMinMinutes, sports, min_points: form.minPoints },
    }
  }

  /** The saved target, or null when it could not be saved. */
  async function save(): Promise<Target | null> {
    if (windowError.value) {
      error.value = windowError.value
      return null
    }
    isSaving.value = true
    error.value = null
    saved.value = false
    try {
      const tid = targetId()
      const target =
        tid === null
          ? await api.createTarget(groupId(), toPayload())
          : await api.updateTarget(groupId(), tid, toPayload())
      fill(target)
      saved.value = true
      return target
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not save the target'
      return null
    } finally {
      isSaving.value = false
    }
  }

  async function remove(): Promise<boolean> {
    const tid = targetId()
    if (tid === null) return false
    isSaving.value = true
    error.value = null
    try {
      await api.deleteTarget(groupId(), tid)
      exists.value = false
      return true
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not remove the target'
      return false
    } finally {
      isSaving.value = false
    }
  }

  watch([groupId, targetId, kind], load, { immediate: true })

  return { form, exists, isLoading, isSaving, saved, error, windowError, load, save, remove }
}
