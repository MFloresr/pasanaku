import { defineStore } from 'pinia'
import { ref } from 'vue'
import { contributionsApi, groupsApi, roundsApi, type GroupPayload } from '@/api/endpoints'
import type { ActivityEntry, ContributionStatus, FeeStatus, Group, History, OrderMode } from '@/api/types'

export const useGroupsStore = defineStore('groups', () => {
  const list = ref<Group[]>([])
  const listLoaded = ref(false)
  const current = ref<Group | null>(null)
  const history = ref<History | null>(null)
  const activity = ref<ActivityEntry[]>([])

  async function loadList() {
    list.value = await groupsApi.list()
    listLoaded.value = true
  }

  async function load(id: number) {
    if (current.value?.id !== id) {
      current.value = null
      history.value = null
      activity.value = []
    }
    current.value = await groupsApi.get(id)
  }

  /** History and activity are refreshed after every change so the screen never shows stale data. */
  async function loadExtras(id: number) {
    const [h, a] = await Promise.all([groupsApi.history(id), groupsApi.activity(id)])
    history.value = h
    activity.value = a
  }

  async function reload(id: number) {
    await Promise.all([load(id), loadExtras(id)])
  }

  async function create(data: GroupPayload) {
    const group = await groupsApi.create(data)
    listLoaded.value = false
    return group
  }

  async function join(code: string) {
    const group = await groupsApi.join(code)
    listLoaded.value = false
    return group
  }

  async function update(id: number, data: Partial<GroupPayload>) {
    current.value = await groupsApi.update(id, data)
    await loadExtras(id)
  }

  async function newInviteCode(id: number) {
    current.value = await groupsApi.newInviteCode(id)
    await loadExtras(id)
  }

  async function setOrder(id: number, memberships: number[]) {
    current.value = await groupsApi.setOrder(id, memberships)
    await loadExtras(id)
  }

  async function removeMember(id: number, membership: number) {
    current.value = await groupsApi.removeMember(id, membership)
    listLoaded.value = false
    await loadExtras(id)
  }

  async function start(id: number, mode: OrderMode) {
    current.value = await groupsApi.start(id, mode)
    listLoaded.value = false
    await loadExtras(id)
  }

  async function cancel(id: number) {
    current.value = await groupsApi.cancel(id)
    listLoaded.value = false
    await loadExtras(id)
  }

  async function leave(id: number) {
    await groupsApi.leave(id)
    current.value = null
    listLoaded.value = false
  }

  async function closeRound(groupId: number, roundId: number) {
    await roundsApi.close(roundId)
    listLoaded.value = false  // "Mis pasanakus" shows the current round of each group
    await reload(groupId)
  }

  async function setContribution(groupId: number, contributionId: number, status: ContributionStatus) {
    await contributionsApi.setStatus(contributionId, status)
    listLoaded.value = false
    await reload(groupId)
  }

  async function setFee(groupId: number, contributionId: number, status: Exclude<FeeStatus, 'sin_multa'>) {
    await contributionsApi.setFee(contributionId, status)
    listLoaded.value = false
    await reload(groupId)
  }

  return {
    list, listLoaded, current, history, activity,
    loadList, load, loadExtras, reload, create, join, update, newInviteCode, setOrder, removeMember, start, cancel, leave, closeRound, setContribution, setFee,
  }
})
