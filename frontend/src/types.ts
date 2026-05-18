export type User = {
  id: string
  username: string
  email: string
  created_at: string
}

export type Group = {
  id: string
  name: string
  description: string | null
  members: string[]
  admin_id: string
  is_public: boolean
  created_at: string
}

export type Message = {
  id: string
  sender_id: string
  receiver_id: string | null
  group_id: string | null
  content: string
  created_at: string
  read_by: string[]
}

export type PaginatedMessages = {
  items: Message[]
  total: number
  skip: number
  limit: number
}

export type ChatTarget = {
  kind: 'direct' | 'group'
  id: string
  title: string
}

export type ConversationSummary = {
  kind: 'direct' | 'group'
  id: string
  title: string
  lastMessage: string
  lastMessageAt: string
  unreadCount: number
}
