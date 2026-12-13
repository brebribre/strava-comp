<script setup lang="ts">
import { useRoute } from 'vue-router'

import { useGroup } from '@/hooks/useGroup'
import { useInviteLink } from '@/hooks/useInviteLink'
import AppButton from '@/reusables/AppButton.vue'
import TabLink from '@/reusables/TabLink.vue'
import PageTitle from '@/reusables/PageTitle.vue'
import IconLink from '~icons/material-symbols/link-rounded'

const route = useRoute()
const { group } = useGroup(() => Number(route.params.id))
const { copy, copied } = useInviteLink(() => group.value?.invite_code)
</script>

<template>
  <header class="mb-6 border-b border-line">
    <div class="mb-3 flex items-start justify-between gap-3 sm:mb-4 sm:items-center">
      <div class="min-w-0">
        <PageTitle>{{ group?.name ?? 'Group' }}</PageTitle>
        <p v-if="group" class="mt-0.5 text-sm text-ink-muted">
          {{ group.member_count }} member{{ group.member_count === 1 ? '' : 's' }}
        </p>
      </div>
      <AppButton v-if="group" variant="secondary" class="shrink-0" @click="copy">
        <IconLink class="size-4" aria-hidden="true" />
        {{ copied ? 'Copied' : 'Invite' }}
      </AppButton>
    </div>

    <nav class="-mb-px flex gap-5 overflow-x-auto whitespace-nowrap sm:gap-6">
      <TabLink :to="{ name: 'group-summary', params: { id: route.params.id } }" label="Summary" />
      <TabLink :to="{ name: 'group-feed', params: { id: route.params.id } }" label="Feed" />
      <TabLink :to="{ name: 'group-settings', params: { id: route.params.id } }" label="Settings" />
    </nav>
  </header>
</template>
