import { request } from '@/api/request'
import type {
  Group,
  GroupFeed,
  GroupMember,
  GroupSummary,
  GroupTrend,
  LearningPost,
  LearningPostWrite,
  Target,
  TargetHistory,
  TargetProgress,
  TargetReport,
  TargetWrite,
  TelegramSettings,
  TelegramTestResult,
} from '@/types/api'

export function useGroupApi() {
  return {
    list: () => request<Group[]>('GET', '/groups'),
    create: (name: string) => request<Group>('POST', '/groups', { name }),
    join: (inviteCode: string) => request<Group>('POST', '/groups/join', { invite_code: inviteCode }),
    members: (groupId: number) => request<GroupMember[]>('GET', `/groups/${groupId}/members`),
    summary: (groupId: number, days: number) =>
      request<GroupSummary>('GET', `/groups/${groupId}/summary?days=${days}`),
    trend: (groupId: number, days: number) =>
      request<GroupTrend>('GET', `/groups/${groupId}/trend?days=${days}`),
    targets: (groupId: number) => request<Target[]>('GET', `/groups/${groupId}/targets`),
    target: (groupId: number, targetId: number) =>
      request<Target>('GET', `/groups/${groupId}/targets/${targetId}`),
    createTarget: (groupId: number, target: TargetWrite) =>
      request<Target>('POST', `/groups/${groupId}/targets`, target),
    updateTarget: (groupId: number, targetId: number, target: TargetWrite) =>
      request<Target>('PUT', `/groups/${groupId}/targets/${targetId}`, target),
    deleteTarget: (groupId: number, targetId: number) =>
      request<void>('DELETE', `/groups/${groupId}/targets/${targetId}`),
    /** Progress on every running, upcoming or just-ended target. */
    targetHistory: (groupId: number, targetId: number, weeks = 12) =>
      request<TargetHistory>('GET', `/groups/${groupId}/targets/${targetId}/history?weeks=${weeks}`),
    targetsProgress: (groupId: number) =>
      request<TargetProgress[]>('GET', `/groups/${groupId}/targets/progress`),
    createLearning: (groupId: number, post: LearningPostWrite) =>
      request<LearningPost>('POST', `/groups/${groupId}/learning`, post),
    updateLearning: (groupId: number, postId: number, post: LearningPostWrite) =>
      request<LearningPost>('PUT', `/groups/${groupId}/learning/${postId}`, post),
    deleteLearning: (groupId: number, postId: number) =>
      request<void>('DELETE', `/groups/${groupId}/learning/${postId}`),
    reports: (groupId: number) => request<TargetReport[]>('GET', `/groups/${groupId}/reports`),
    telegram: (groupId: number) => request<TelegramSettings>('GET', `/groups/${groupId}/telegram`),
    disconnectTelegram: (groupId: number) =>
      request<TelegramSettings>('DELETE', `/groups/${groupId}/telegram`),
    testTelegram: (groupId: number) =>
      request<TelegramTestResult>('POST', `/groups/${groupId}/telegram/test`),
    feed: (groupId: number, limit: number, before?: string | null) =>
      request<GroupFeed>(
        'GET',
        `/groups/${groupId}/feed?limit=${limit}${before ? `&before=${encodeURIComponent(before)}` : ''}`,
      ),
  }
}
