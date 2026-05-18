import type { Group, PaginatedMessages, User } from './types'

const apiBase = ((import.meta.env.VITE_API_URL as string | undefined) ?? '/api').replace(/\/$/, '')

type AuthResponse = {
  user: User
  token: { access_token: string; token_type: string }
}

async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers ?? {}),
    },
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Request failed' }))
    throw new Error(error.detail ?? 'Request failed')
  }

  return response.json() as Promise<T>
}

export async function register(payload: { username: string; email: string; password: string }) {
  return request<AuthResponse>('/auth/register', { method: 'POST', body: JSON.stringify(payload) })
}

export async function login(payload: { email: string; password: string }) {
  return request<AuthResponse>('/auth/login', { method: 'POST', body: JSON.stringify(payload) })
}

export async function me(token: string) {
  return request<User>('/auth/me', {}, token)
}

export async function searchUsers(query: string, token: string) {
  return request<User[]>(`/users?query=${encodeURIComponent(query)}`, {}, token)
}

export async function getUser(userId: string, token: string) {
  return request<User>(`/users/${userId}`, {}, token)
}

export async function publicGroups(token: string) {
  return request<Group[]>('/groups/public', {}, token)
}

export async function createGroup(payload: { name: string; description?: string; is_public: boolean }, token: string) {
  return request<Group>('/groups', { method: 'POST', body: JSON.stringify(payload) }, token)
}

export async function joinGroup(groupId: string, token: string) {
  return request<Group>(`/groups/${groupId}/join`, { method: 'POST' }, token)
}

export async function directHistory(peerId: string, token: string) {
  return request<PaginatedMessages>(`/messages/direct/${peerId}`, {}, token)
}

export async function groupHistory(groupId: string, token: string) {
  return request<PaginatedMessages>(`/messages/group/${groupId}`, {}, token)
}

export function getApiBase() {
  return apiBase
}
