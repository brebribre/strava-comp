<script setup lang="ts">
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Title,
  Tooltip,
} from 'chart.js'
import { Bar } from 'vue-chartjs'

// Registering only what's used keeps the bundle down — Chart.js is tree-shakeable.
ChartJS.register(Title, Tooltip, Legend, BarElement, CategoryScale, LinearScale)

defineProps<{ data: any; options?: any; height?: number }>()
</script>

<template>
  <!-- Shorter on a phone, where 320px of chart is most of the screen. A fixed height still
       wins when the caller passes one. -->
  <div :class="height ? '' : 'h-60 sm:h-80'" :style="height ? { height: `${height}px` } : undefined">
    <Bar :data="data" :options="options" />
  </div>
</template>
