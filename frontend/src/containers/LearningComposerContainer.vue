<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute } from 'vue-router'

import { MAX_POINTS, useLearningPost, type EditablePost } from '@/hooks/useLearningPost'
import AppAlert from '@/reusables/AppAlert.vue'
import AppButton from '@/reusables/AppButton.vue'
import AppInput from '@/reusables/AppInput.vue'
import AppModal from '@/reusables/AppModal.vue'
import IconAdd from '~icons/material-symbols/add-rounded'
import IconClose from '~icons/material-symbols/close-rounded'

/**
 * The "what did you learn" form: a topic and a few key points. Opens empty to share
 * something new, or filled in with `post` to edit one.
 */
const props = defineProps<{ post?: EditablePost }>()
const emit = defineEmits<{ close: [] }>()

const route = useRoute()
const { form, editingId, isSaving, error, canAddPoint, canSubmit, start, addPoint, removePoint, submit } =
  useLearningPost(() => Number(route.params.id))

onMounted(() => start(props.post))

async function handleSubmit() {
  if (await submit()) emit('close')
}
</script>

<template>
  <AppModal :title="editingId === null ? 'Share what you learned' : 'Edit your post'" @close="emit('close')">
    <form class="space-y-4" @submit.prevent="handleSubmit">
      <AppAlert v-if="error" tone="error">{{ error }}</AppAlert>

      <AppInput v-model="form.topic" label="Topic" placeholder="What did you study?" />

      <div>
        <span class="mb-1.5 block text-xs font-medium text-ink-muted">Key points</span>
        <ol class="space-y-2">
          <li v-for="(_, index) in form.points" :key="index" class="flex items-start gap-2">
            <span class="w-4 shrink-0 pt-2.5 text-sm tabular-nums text-ink-subtle">{{ index + 1 }}</span>
            <textarea
              v-model="form.points[index]"
              rows="2"
              :placeholder="index === 0 ? 'One thing you took away' : ''"
              class="min-w-0 flex-1 resize-y rounded-md border border-line bg-surface px-3 py-2 text-base text-ink lg:text-sm outline-none placeholder:text-ink-subtle transition-colors duration-(--duration-quick) focus:border-ink"
            />
            <button
              v-if="form.points.length > 1"
              type="button"
              :aria-label="`Remove point ${index + 1}`"
              class="-mr-1.5 rounded-md p-2.5 text-ink-subtle lg:mr-0 lg:mt-1 lg:p-1.5 transition-colors duration-(--duration-quick) hover:bg-raised hover:text-ink"
              @click="removePoint(index)"
            >
              <IconClose class="size-5 lg:size-4" />
            </button>
          </li>
        </ol>
        <AppButton v-if="canAddPoint" variant="ghost" class="mt-2 -ml-4 lg:-ml-3.5" @click="addPoint">
          <IconAdd class="size-4" /> Add a point
        </AppButton>
        <p v-else class="mt-2 text-xs text-ink-subtle">Up to {{ MAX_POINTS }} points.</p>
      </div>

      <!-- On a phone: the main action full width at the bottom of the sheet, cancel above. -->
      <div class="flex flex-col-reverse gap-2 pt-1 sm:flex-row sm:justify-end">
        <AppButton variant="ghost" @click="emit('close')">Cancel</AppButton>
        <AppButton type="submit" :loading="isSaving" :disabled="!canSubmit">
          {{ editingId === null ? 'Post' : 'Save' }}
        </AppButton>
      </div>
    </form>
  </AppModal>
</template>
