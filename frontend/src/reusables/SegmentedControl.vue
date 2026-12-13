<script setup lang="ts" generic="T extends string | number">
/**
 * One choice out of a few, drawn as a single control rather than a row of buttons: the
 * period pickers, the metric switches. On a phone it can stretch to the full width with
 * equal segments, so every option is a thumb-sized target and the row never wraps.
 */
withDefaults(
  defineProps<{
    options: readonly { value: T; label: string }[]
    label: string
    stretch?: boolean
  }>(),
  { stretch: false },
)
const model = defineModel<T>({ required: true })
</script>

<template>
  <div
    role="group"
    :aria-label="label"
    :class="[
      'inline-flex gap-0.5 rounded-lg bg-raised p-0.5',
      stretch ? 'flex w-full sm:inline-flex sm:w-auto' : '',
    ]"
  >
    <button
      v-for="option in options"
      :key="String(option.value)"
      type="button"
      :aria-pressed="model === option.value"
      :class="[
        'min-h-10 whitespace-nowrap rounded-md px-2 text-sm font-medium sm:px-3 lg:min-h-8',
        'transition-colors duration-(--duration-quick) ease-(--ease-out-soft)',
        'focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent',
        stretch ? 'flex-1 sm:flex-none' : '',
        model === option.value
          ? 'bg-accent text-accent-contrast'
          : 'text-ink-muted hover:text-ink',
      ]"
      @click="model = option.value"
    >
      {{ option.label }}
    </button>
  </div>
</template>
