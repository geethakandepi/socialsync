import { FormEvent, useEffect, useState } from 'react'

import { createGroup, directHistory, getUser, groupHistory, joinGroup, login, me, publicGroups, register, searchUsers } from './api'
import { useChatSocket } from './hooks/useChatSocket'
import type { ChatTarget, ConversationSummary, Group, Message, User } from './types'

type AuthMode = 'login' | 'register'

type AuthState = {
  user: User | null
  token: string | null
}

const savedUser = window.localStorage.getItem('socialsync_user')
const savedToken = window.localStorage.getItem('socialsync_token')

export default function App() {
  const [authMode, setAuthMode] = useState<AuthMode>('login')
  const [auth, setAuth] = useState<AuthState>({ user: savedUser ? (JSON.parse(savedUser) as User) : null, token: savedToken })
  const [authForm, setAuthForm] = useState({ username: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [users, setUsers] = useState<User[]>([])
  const [groups, setGroups] = useState<Group[]>([])
  const [messages, setMessages] = useState<Message[]>([])
  const [selectedTarget, setSelectedTarget] = useState<ChatTarget | null>(null)
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [composer, setComposer] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [groupForm, setGroupForm] = useState({ name: '', description: '', is_public: true })

  const upsertConversation = (conversation: Omit<ConversationSummary, 'unreadCount'> & { unreadCount?: number }, preserveUnread = false) => {
    setConversations((current) => {
      const existing = current.find((item) => item.kind === conversation.kind && item.id === conversation.id)
      const unreadCount = preserveUnread ? existing?.unreadCount ?? conversation.unreadCount ?? 0 : conversation.unreadCount ?? existing?.unreadCount ?? 0
      const nextConversation: ConversationSummary = {
        kind: conversation.kind,
        id: conversation.id,
        title: conversation.title,
        lastMessage: conversation.lastMessage,
        lastMessageAt: conversation.lastMessageAt,
        unreadCount,
      }

      const filtered = current.filter((item) => !(item.kind === conversation.kind && item.id === conversation.id))
      return [nextConversation, ...filtered].sort((left, right) => right.lastMessageAt.localeCompare(left.lastMessageAt))
    })
  }

  const markConversationRead = (target: ChatTarget) => {
    setConversations((current) =>
      current.map((item) => (item.kind === target.kind && item.id === target.id ? { ...item, unreadCount: 0 } : item)),
    )
  }

  const loadConversation = async (target: ChatTarget) => {
    if (!auth.token) {
      return
    }

    setSelectedTarget(target)
    setMessages([])
    markConversationRead(target)

    const result = target.kind === 'direct' ? await directHistory(target.id, auth.token) : await groupHistory(target.id, auth.token)
    setMessages(result.items.reverse())

    const latestMessage = result.items[0]
    if (latestMessage) {
      upsertConversation(
        {
          kind: target.kind,
          id: target.id,
          title: target.title,
          lastMessage: latestMessage.content,
          lastMessageAt: latestMessage.created_at,
          unreadCount: 0,
        },
        true,
      )
    } else {
      upsertConversation(
        {
          kind: target.kind,
          id: target.id,
          title: target.title,
          lastMessage: 'No messages yet',
          lastMessageAt: new Date().toISOString(),
          unreadCount: 0,
        },
        true,
      )
    }
  }

  const openDirectConversation = async (userId: string) => {
    if (!auth.token) {
      return
    }

    const user = await getUser(userId, auth.token)
    await loadConversation({ kind: 'direct', id: user.id, title: user.username })
  }

  useEffect(() => {
    if (!auth.token || !auth.user) {
      return
    }

    void Promise.all([publicGroups(auth.token), me(auth.token)])
      .then(([groupList, meResult]) => {
        setGroups(groupList)
        setAuth((current) => ({ ...current, user: meResult }))
        setConversations((current) => {
          const groupSummaries = groupList.map((group) => ({
            kind: 'group' as const,
            id: group.id,
            title: group.name,
            lastMessage: group.description ?? 'Public group',
            lastMessageAt: group.created_at,
            unreadCount: current.find((item) => item.kind === 'group' && item.id === group.id)?.unreadCount ?? 0,
          }))

          const directSummaries = current.filter((item) => item.kind === 'direct')
          return [...directSummaries, ...groupSummaries].sort((left, right) => right.lastMessageAt.localeCompare(left.lastMessageAt))
        })
      })
      .catch((fetchError: Error) => setError(fetchError.message))
  }, [auth.token])

  useEffect(() => {
    if (!auth.token || !auth.user) {
      return
    }

    window.localStorage.setItem('socialsync_user', JSON.stringify(auth.user))
    window.localStorage.setItem('socialsync_token', auth.token)
  }, [auth.token, auth.user])

  const { connected, send } = useChatSocket(auth.user?.id ?? null, auth.token, (event) => {
    if (event.event === 'receive_message') {
      const message = event.payload as Message
      const isCurrentGroup = selectedTarget?.kind === 'group' && selectedTarget.id === message.group_id
      const isCurrentDirect = selectedTarget?.kind === 'direct' && (selectedTarget.id === message.sender_id || message.sender_id === auth.user?.id)

      if (message.group_id) {
        upsertConversation({
          kind: 'group',
          id: message.group_id,
          title: groups.find((group) => group.id === message.group_id)?.name ?? 'Group',
          lastMessage: message.content,
          lastMessageAt: message.created_at,
          unreadCount: isCurrentGroup ? 0 : 1,
        }, isCurrentGroup)

        if (isCurrentGroup) {
          setMessages((current) => [message, ...current])
        }
        return
      }

      const senderId = message.sender_id
      const isSelfMessage = senderId === auth.user?.id
      const directTitle = isSelfMessage ? auth.user?.username ?? 'You' : users.find((user) => user.id === senderId)?.username ?? 'Direct message'

      upsertConversation({
        kind: 'direct',
        id: isSelfMessage && selectedTarget?.kind === 'direct' ? selectedTarget.id : senderId,
        title: directTitle,
        lastMessage: message.content,
        lastMessageAt: message.created_at,
        unreadCount: isCurrentDirect ? 0 : 1,
      }, isCurrentDirect)

      if (isCurrentDirect) {
        setMessages((current) => [message, ...current])
        return
      }

      if (!isSelfMessage) {
        void (async () => {
          if (users.some((user) => user.id === senderId)) {
            return
          }

          try {
            const sender = await getUser(senderId, auth.token as string)
            upsertConversation({
              kind: 'direct',
              id: sender.id,
              title: sender.username,
              lastMessage: message.content,
              lastMessageAt: message.created_at,
              unreadCount: 1,
            })
          } catch {
            upsertConversation({
              kind: 'direct',
              id: senderId,
              title: 'Direct message',
              lastMessage: message.content,
              lastMessageAt: message.created_at,
              unreadCount: 1,
            })
          }
        })()
      }
    }
    if (event.event === 'group_joined') {
      setGroups((current) => {
        const group = event.payload as Group
        return current.some((item) => item.id === group.id) ? current.map((item) => (item.id === group.id ? group : item)) : [group, ...current]
      })
    }
  })

  const handleAuthSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response =
        authMode === 'register'
          ? await register(authForm)
          : await login({ email: authForm.email, password: authForm.password })

      setAuth({ user: response.user, token: response.token.access_token })
      setSelectedTarget(null)
      setMessages([])
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  const handleSend = () => {
    if (!composer.trim() || !selectedTarget) {
      return
    }

    const payload = { content: composer.trim() }
    if (selectedTarget.kind === 'direct') {
      send('send_message', { ...payload, receiver_id: selectedTarget.id })
      upsertConversation({
        kind: 'direct',
        id: selectedTarget.id,
        title: selectedTarget.title,
        lastMessage: payload.content,
        lastMessageAt: new Date().toISOString(),
        unreadCount: 0,
      }, true)
    } else {
      send('send_message', { ...payload, group_id: selectedTarget.id })
      upsertConversation({
        kind: 'group',
        id: selectedTarget.id,
        title: selectedTarget.title,
        lastMessage: payload.content,
        lastMessageAt: new Date().toISOString(),
        unreadCount: 0,
      }, true)
    }
    setComposer('')
  }

  const handleCreateGroup = async (event: FormEvent) => {
    event.preventDefault()
    if (!auth.token) {
      return
    }

    const created = await createGroup(groupForm, auth.token)
    setGroups((current) => [created, ...current])
    setGroupForm({ name: '', description: '', is_public: true })
  }

  const handleSearch = async () => {
    if (!auth.token || !searchQuery.trim()) {
      return
    }

    const result = await searchUsers(searchQuery.trim(), auth.token)
    setUsers(result)
  }

  const handleJoinGroup = async (groupId: string) => {
    if (!auth.token) {
      return
    }

    const joined = await joinGroup(groupId, auth.token)
    setGroups((current) => current.map((group) => (group.id === joined.id ? joined : group)))
  }

  if (!auth.user || !auth.token) {
    return (
      <div className="auth-shell">
        <div className="auth-panel">
          <div className="brand-mark">SocialSync</div>
          <h1>Real-time conversations for private circles and public communities.</h1>
          <p>FastAPI, MongoDB, WebSockets, and JWT-authenticated chat in one focused workspace.</p>

          <div className="auth-tabs">
            <button className={authMode === 'login' ? 'tab active' : 'tab'} onClick={() => setAuthMode('login')} type="button">Login</button>
            <button className={authMode === 'register' ? 'tab active' : 'tab'} onClick={() => setAuthMode('register')} type="button">Register</button>
          </div>

          <form className="auth-form" onSubmit={handleAuthSubmit}>
            {authMode === 'register' && (
              <input placeholder="Username" value={authForm.username} onChange={(event) => setAuthForm({ ...authForm, username: event.target.value })} />
            )}
            <input placeholder="Email" type="email" value={authForm.email} onChange={(event) => setAuthForm({ ...authForm, email: event.target.value })} />
            <input placeholder="Password" type="password" value={authForm.password} onChange={(event) => setAuthForm({ ...authForm, password: event.target.value })} />
            {error ? <div className="error-banner">{error}</div> : null}
            <button type="submit" disabled={loading}>{loading ? 'Working...' : authMode === 'register' ? 'Create account' : 'Sign in'}</button>
          </form>
        </div>
      </div>
    )
  }

  const selectedLabel = selectedTarget?.title ?? 'Select a person or group'

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <section className="profile-card">
          <div>
            <span className={connected ? 'presence online' : 'presence offline'} />
            <h2>{auth.user.username}</h2>
            <p>{auth.user.email}</p>
          </div>
        </section>

        <section className="panel-block">
          <h3>Inbox</h3>
          <div className="list-stack">
            {conversations.length === 0 ? (
              <div className="inbox-empty">Recent chats will appear here.</div>
            ) : (
              conversations.map((conversation) => (
                <button
                  key={`${conversation.kind}-${conversation.id}`}
                  className={selectedTarget?.kind === conversation.kind && selectedTarget.id === conversation.id ? 'list-item inbox-item active-conversation' : 'list-item inbox-item'}
                  type="button"
                  onClick={() => void loadConversation({ kind: conversation.kind, id: conversation.id, title: conversation.title })}
                >
                  <div className="inbox-row">
                    <strong>{conversation.title}</strong>
                    {conversation.unreadCount > 0 ? <span className="unread-badge">{conversation.unreadCount}</span> : null}
                  </div>
                  <span>{conversation.lastMessage}</span>
                </button>
              ))
            )}
          </div>
        </section>

        <section className="panel-block">
          <h3>Discover</h3>
          <div className="search-row">
            <input placeholder="Search users" value={searchQuery} onChange={(event) => setSearchQuery(event.target.value)} />
            <button type="button" onClick={() => void handleSearch()}>Search</button>
          </div>
          <div className="list-stack">
            {users.map((user) => (
              <button key={user.id} className="list-item" type="button" onClick={() => void loadConversation({ kind: 'direct', id: user.id, title: user.username })}>
                <strong>{user.username}</strong>
                <span>{user.email}</span>
              </button>
            ))}
          </div>
        </section>

        <section className="panel-block">
          <h3>Public Groups</h3>
          <div className="list-stack">
            {groups.map((group) => (
              <div className="list-item group-item" key={group.id}>
                <button type="button" onClick={() => void loadConversation({ kind: 'group', id: group.id, title: group.name })}>
                  <strong>{group.name}</strong>
                  <span>{group.description ?? 'No description yet'}</span>
                </button>
                {group.is_public ? (
                  <button className="small-button" type="button" onClick={() => void handleJoinGroup(group.id)}>
                    Join
                  </button>
                ) : null}
              </div>
            ))}
          </div>
        </section>

        <section className="panel-block">
          <h3>Create Group</h3>
          <form className="group-form" onSubmit={handleCreateGroup}>
            <input placeholder="Name" value={groupForm.name} onChange={(event) => setGroupForm({ ...groupForm, name: event.target.value })} />
            <textarea placeholder="Description" value={groupForm.description} onChange={(event) => setGroupForm({ ...groupForm, description: event.target.value })} />
            <label className="checkbox-row">
              <input type="checkbox" checked={groupForm.is_public} onChange={(event) => setGroupForm({ ...groupForm, is_public: event.target.checked })} />
              Public group
            </label>
            <button type="submit">Create</button>
          </form>
        </section>
      </aside>

      <main className="chat-panel">
        <header className="chat-header">
          <div>
            <span className="eyebrow">Live Chat</span>
            <h1>{selectedLabel}</h1>
          </div>
          <button className="ghost-button" type="button" onClick={() => setAuth({ user: null, token: null })}>
            Sign out
          </button>
        </header>

        <section className="message-stream">
          {messages.length === 0 ? (
            <div className="empty-state">Pick a conversation, then send a message to start the stream.</div>
          ) : (
            messages.map((message) => (
              <article key={message.id} className={message.sender_id === auth.user?.id ? 'message bubble-self' : 'message bubble-peer'}>
                <div>{message.content}</div>
                <time>{new Date(message.created_at).toLocaleString()}</time>
              </article>
            ))
          )}
        </section>

        <footer className="composer">
          <input
            placeholder={selectedTarget ? 'Write a message...' : 'Select a chat first'}
            value={composer}
            onChange={(event) => setComposer(event.target.value)}
            disabled={!selectedTarget}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault()
                handleSend()
              }
            }}
          />
          <button type="button" onClick={handleSend} disabled={!selectedTarget || !composer.trim()}>
            Send
          </button>
        </footer>
      </main>
    </div>
  )
}
