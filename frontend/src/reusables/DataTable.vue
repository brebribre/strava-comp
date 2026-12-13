<script setup lang="ts" generic="T extends object">
export interface Column {
  key: string
  label: string
  align?: 'left' | 'right'
}

withDefaults(defineProps<{ columns: Column[]; rows: T[]; rowKey: keyof T; stack?: boolean }>(), {
  stack: false,
})

// Columns are addressed by string key, which a typed row object can't be indexed with
// directly. Narrowing here keeps callers free of index signatures on their models.
function cell(row: T, key: string): unknown {
  return (row as Record<string, unknown>)[key]
}
</script>

<template>
  <!-- Stacked, below sm: a table wider than a phone either scrolls sideways or squeezes
       every number into a sliver. Instead each row becomes a block, the first column as
       its heading and the rest as labelled values in two columns. -->
  <ul v-if="stack" class="divide-y divide-line sm:hidden">
    <li v-for="row in rows" :key="String(row[rowKey])" class="py-3 first:pt-0 last:pb-0">
      <p class="text-sm text-ink">
        <slot :name="columns[0].key" :row="row">{{ cell(row, columns[0].key) }}</slot>
      </p>
      <dl class="mt-2 grid grid-cols-2 gap-x-4 gap-y-2">
        <div v-for="column in columns.slice(1)" :key="column.key" class="min-w-0">
          <dt class="text-2xs uppercase tracking-wide text-ink-subtle">{{ column.label }}</dt>
          <dd class="truncate text-sm tabular-nums text-ink">
            <slot :name="column.key" :row="row">{{ cell(row, column.key) }}</slot>
          </dd>
        </div>
      </dl>
    </li>
  </ul>

  <div :class="['overflow-x-auto', stack ? 'hidden sm:block' : '']">
    <table class="w-full text-sm">
      <thead>
        <tr class="border-b border-line">
          <th
            v-for="column in columns"
            :key="column.key"
            :class="[
              'whitespace-nowrap px-3 py-2 text-2xs font-medium uppercase tracking-wide text-ink-subtle',
              column.align === 'right' ? 'text-right' : 'text-left',
            ]"
          >
            {{ column.label }}
          </th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="row in rows"
          :key="String(row[rowKey])"
          class="border-b border-line/60 transition-colors duration-(--duration-quick) last:border-0 hover:bg-raised"
        >
          <td
            v-for="column in columns"
            :key="column.key"
            :class="[
              'px-3 py-3 text-ink',
              column.align === 'right' ? 'text-right tabular-nums' : 'text-left',
            ]"
          >
            <slot :name="column.key" :row="row">{{ cell(row, column.key) }}</slot>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
