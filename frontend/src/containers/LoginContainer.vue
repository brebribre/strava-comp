<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuth } from '@/hooks/useAuth'
import { useLoginError } from '@/hooks/useLoginError'
import AppAlert from '@/reusables/AppAlert.vue'
import AppButton from '@/reusables/AppButton.vue'
import AppLogo from '@/reusables/AppLogo.vue'
import AppCard from '@/reusables/AppCard.vue'

const route = useRoute()
const router = useRouter()
const { login, canUseDemo, loginAsDemo } = useAuth()

const isStartingDemo = ref(false)
const demoError = ref<string | null>(null)

async function startDemo() {
  isStartingDemo.value = true
  demoError.value = null
  try {
    await loginAsDemo()
    router.push({ name: 'recap' })
  } catch {
    demoError.value = 'The demo needs the local backend started with DEV_LOGIN_ENABLED=true.'
  } finally {
    isStartingDemo.value = false
  }
}
const { message } = useLoginError(
  () => (route.query.error ?? route.query.invite_error) as string | undefined,
)
</script>

<template>
  <AppCard class="w-full max-w-md">
    <div class="text-center">
      <AppLogo size="lg" align="center" />
      <p class="mt-3 text-sm text-ink-muted">Compare training with your group.</p>

      <AppAlert v-if="message" tone="error" class="mt-4">{{ message }}</AppAlert>

      <AppButton class="mt-6 w-full" @click="login()">Connect with Strava</AppButton>

      <!-- Development builds only: a seeded account for trying the app without Strava. -->
      <template v-if="canUseDemo">
        <AppButton
          variant="secondary"
          class="mt-2 w-full"
          :loading="isStartingDemo"
          @click="startDemo"
        >
          Try the demo account
        </AppButton>
        <AppAlert v-if="demoError" tone="error" class="mt-3">{{ demoError }}</AppAlert>
      </template>
    </div>
  </AppCard>
</template>
