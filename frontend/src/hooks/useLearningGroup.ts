import { computed, onMounted, ref, watch } from 'vue'

import { useGroups } from '@/hooks/useGroups'

const LAST_GROUP_KEY = 'bruderbande:learning-group'

function lastUsed(): number | null {
  try {
    const value = Number(localStorage.getItem(LAST_GROUP_KEY))
    return Number.isFinite(value) && value > 0 ? value : null
  } catch {
    return null
  }
}

/**
 * Which group a learning post goes to.
 *
 * From inside a group that group is the answer, and nothing is asked. From anywhere else —
 * the Add tab on the recap, say — the post still has to land in one group: with a single
 * group it goes there; with several, the athlete picks, starting from the group they last
 * posted to, so the usual case is one tap.
 */
export function useLearningGroup(fixedGroupId: () => number | null) {
  const { groups, isLoading, refresh } = useGroups()
  const chosen = ref<number | null>(null)

  onMounted(() => {
    if (fixedGroupId() === null) refresh()
  })

  // Settle on a default once the list is in: the last group used if it's still one of
  // theirs, otherwise the first.
  watch(groups, (list) => {
    if (chosen.value !== null && list.some((group) => group.id === chosen.value)) return
    const last = lastUsed()
    chosen.value = list.find((group) => group.id === last)?.id ?? list[0]?.id ?? null
  })

  const groupId = computed(() => fixedGroupId() ?? chosen.value)
  /** Only worth asking when the post isn't tied to a group and there is a real choice. */
  const needsChoice = computed(() => fixedGroupId() === null && groups.value.length > 1)
  /** Not in any group: there is nowhere to post. */
  const hasNoGroup = computed(
    () => fixedGroupId() === null && !isLoading.value && groups.value.length === 0,
  )

  function remember() {
    if (groupId.value === null) return
    try {
      localStorage.setItem(LAST_GROUP_KEY, String(groupId.value))
    } catch {
      // Private mode and the like: the default just won't carry over.
    }
  }

  return { groups, chosen, groupId, needsChoice, hasNoGroup, isLoading, remember }
}
