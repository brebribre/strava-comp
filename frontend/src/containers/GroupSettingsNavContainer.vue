<script setup lang="ts">
import { useRoute } from 'vue-router'

const route = useRoute()

function lit(item: { prefix: string | null }, isActive: boolean): boolean {
  return isActive || (item.prefix !== null && String(route.name ?? '').startsWith(item.prefix))
}

const items = [
  { name: 'group-settings-members', label: 'Members', prefix: null },
  // Also lit on a target's own editor, which sits under the list.
  { name: 'group-settings-target', label: 'Targets', prefix: 'group-settings-target' },
  { name: 'group-settings-notifications', label: 'Notifications', prefix: null },
]
</script>

<template>
  <nav class="flex gap-1 overflow-x-auto sm:flex-col sm:gap-0.5">
    <router-link
      v-for="item in items"
      :key="item.name"
      :to="{ name: item.name, params: { id: route.params.id } }"
      v-slot="{ href, navigate, isActive }"
      custom
    >
      <a
        :href="href"
        :class="[
          'flex min-h-11 items-center whitespace-nowrap rounded-md px-3 py-2 text-sm transition-colors duration-(--duration-quick) lg:min-h-0',
          lit(item, isActive)
            ? 'bg-accent-soft font-medium text-accent-ink'
            : 'text-ink-muted hover:bg-raised hover:text-ink',
        ]"
        @click="navigate"
      >
        {{ item.label }}
      </a>
    </router-link>
  </nav>
</template>
