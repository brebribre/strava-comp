<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'

defineProps<{ to: RouteLocationRaw; label: string }>()
</script>

<template>
  <!-- v-slot gives isActive, so active and inactive classes are never both applied —
       otherwise conflicting utilities resolve by stylesheet order, not intent. -->
  <router-link v-slot="{ href, navigate, isActive }" :to="to" custom>
    <a
      :href="href"
      :class="[
        // On a phone the tabs share the row equally and stand taller, like a native segmented
        // header; with a mouse they shrink back to words with an underline.
        'relative flex-1 px-1 pb-3 pt-1 text-center text-base transition-colors duration-(--duration-quick) sm:flex-none lg:pb-2.5 lg:pt-0 lg:text-sm',
        isActive ? 'font-medium text-accent-ink' : 'text-ink-subtle hover:text-ink-muted',
      ]"
      @click="navigate"
    >
      {{ label }}
      <!-- The underline scales in from the centre rather than appearing. -->
      <span
        :class="[
          'absolute inset-x-0 bottom-0 h-0.5 origin-center bg-accent lg:h-px',
          'transition-transform duration-(--duration-soft) ease-(--ease-out-soft)',
          isActive ? 'scale-x-100' : 'scale-x-0',
        ]"
        aria-hidden="true"
      />
    </a>
  </router-link>
</template>
