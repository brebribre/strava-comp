import { computed } from 'vue'

import { useColorScheme } from '@/hooks/useColorScheme'

/**
 * Chart palette.
 *
 * Charts render to canvas, so they can't read CSS variables — the values are resolved here
 * instead, per theme. With no hue to separate series, stacked segments are distinguished by
 * lightness, spaced far enough apart to stay legible next to each other. Each ramp starts
 * at the end furthest from its page, so the first (biggest) series is the most legible.
 */
const RAMPS = {
  dark: ['#fafafa', '#cfcfcf', '#a3a3a3', '#7a7a7a', '#555555', '#3a3a3a'],
  light: ['#111a17', '#3d4743', '#66706b', '#8f9894', '#b5bdb9', '#d3d9d6'],
}

// Grid, ticks and legend text: --color-ink-subtle and roughly --color-line of each theme,
// so the axes sit back behind the bars.
const CHART_INK = { dark: '#959595', light: '#5a6460' }
const CHART_GRID = { dark: '#2c3a37', light: '#d6dedb' }

export function useSportColors() {
  const { prefersDark } = useColorScheme()
  const theme = computed(() => (prefersDark.value ? 'dark' : 'light'))

  /**
   * Tone is assigned by position in the sorted list of sports present, not hashed — a hash
   * would scatter adjacent stack segments onto near-identical greys. Reads the theme, so a
   * chart computed from it redraws when the theme changes.
   */
  function colorForIndex(index: number): string {
    const ramp = RAMPS[theme.value]
    return ramp[index % ramp.length]
  }

  function colorFor(sport: string, all: string[] = []): string {
    const index = all.indexOf(sport)
    return colorForIndex(index >= 0 ? index : 0)
  }

  const chartInk = computed(() => CHART_INK[theme.value])
  const chartGrid = computed(() => CHART_GRID[theme.value])

  return { colorFor, colorForIndex, chartInk, chartGrid }
}
