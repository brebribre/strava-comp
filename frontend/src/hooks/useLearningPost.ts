import { computed, reactive, ref } from 'vue'

import { useGroupApi } from '@/api/useGroupApi'
import { ApiError } from '@/api/request'
import { useLearningStore } from '@/stores/useLearningStore'

export const MAX_POINTS = 5
/** The form opens with this many point rows: the usual ask of a learning target. */
const STARTING_POINTS = 3

export interface EditablePost {
  post_id: number
  topic: string
  points: string[]
}

/**
 * Writing, editing and deleting a learning post. Owns the form, so the composer is markup
 * only. Every change tells the learning store, which reloads the feed and the targets.
 */
export function useLearningPost(groupId: () => number) {
  const api = useGroupApi()
  const learning = useLearningStore()

  const form = reactive({ topic: '', points: [] as string[] })
  const editingId = ref<number | null>(null)
  const isSaving = ref(false)
  const error = ref<string | null>(null)

  function start(post?: EditablePost) {
    error.value = null
    editingId.value = post?.post_id ?? null
    form.topic = post?.topic ?? ''
    form.points = post ? [...post.points] : Array.from({ length: STARTING_POINTS }, () => '')
  }

  const filledPoints = computed(() => form.points.map((point) => point.trim()).filter(Boolean))
  const canAddPoint = computed(() => form.points.length < MAX_POINTS)
  const canSubmit = computed(() => form.topic.trim().length > 0 && filledPoints.value.length > 0)

  function addPoint() {
    if (canAddPoint.value) form.points.push('')
  }

  function removePoint(index: number) {
    form.points.splice(index, 1)
    if (!form.points.length) form.points.push('')
  }

  async function submit(): Promise<boolean> {
    if (!canSubmit.value) {
      error.value = 'Add a topic and at least one point'
      return false
    }
    isSaving.value = true
    error.value = null
    const body = { topic: form.topic.trim(), points: filledPoints.value }
    try {
      if (editingId.value === null) await api.createLearning(groupId(), body)
      else await api.updateLearning(groupId(), editingId.value, body)
      learning.changed()
      return true
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not save the post'
      return false
    } finally {
      isSaving.value = false
    }
  }

  async function remove(postId: number): Promise<boolean> {
    error.value = null
    try {
      await api.deleteLearning(groupId(), postId)
      learning.changed()
      return true
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : 'Could not delete the post'
      return false
    }
  }

  return {
    form,
    editingId,
    isSaving,
    error,
    canAddPoint,
    canSubmit,
    start,
    addPoint,
    removePoint,
    submit,
    remove,
  }
}
