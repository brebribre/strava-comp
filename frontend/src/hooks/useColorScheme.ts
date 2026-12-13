import { readonly, ref } from 'vue'

/**
 * Whether the device is in dark mode, kept live.
 *
 * CSS follows the theme on its own; this is for the things drawn outside CSS — chart
 * canvases above all — that have to be handed concrete colours. One listener for the whole
 * app, shared by every caller, so a chart redraws the moment the phone switches theme.
 */
const query =
  typeof window !== 'undefined' && window.matchMedia
    ? window.matchMedia('(prefers-color-scheme: dark)')
    : null

const prefersDark = ref(query ? query.matches : true)

query?.addEventListener('change', (event) => {
  prefersDark.value = event.matches
})

export function useColorScheme() {
  return { prefersDark: readonly(prefersDark) }
}
