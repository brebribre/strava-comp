<script setup lang="ts">
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Title,
  Tooltip,
} from 'chart.js'
import { Line } from 'vue-chartjs'

ChartJS.register(Title, Tooltip, Legend, LineElement, PointElement, BarElement, CategoryScale, LinearScale, Filler)

defineProps<{ data: any; options?: any; height?: number }>()
</script>

<template>
  <div :class="height ? '' : 'h-56 sm:h-72'" :style="height ? { height: `${height}px` } : undefined">
    <Line :data="data" :options="options" />
  </div>
</template>
