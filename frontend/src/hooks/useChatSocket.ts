import { useEffect, useRef, useState } from 'react'

import { getApiBase } from '../api'

type SocketEvent = {
  event: string
  payload: Record<string, unknown>
}

export function useChatSocket(userId: string | null, token: string | null, onEvent: (event: SocketEvent) => void) {
  const socketRef = useRef<WebSocket | null>(null)
  const onEventRef = useRef(onEvent)
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    onEventRef.current = onEvent
  }, [onEvent])

  useEffect(() => {
    if (!userId || !token) {
      setConnected(false)
      return
    }

    const apiBase = getApiBase()
    const wsUrl = ((import.meta.env.VITE_WS_URL as string | undefined) ?? (apiBase.startsWith('http') ? apiBase.replace(/^http/, 'ws') : window.location.origin.replace(/^http/, 'ws'))).replace(/\/$/, '')
    const socket = new WebSocket(`${wsUrl}/ws/chat/${userId}?token=${encodeURIComponent(token)}`)
    socketRef.current = socket

    console.debug('[SocialSync] websocket connecting', { userId, wsUrl })

    socket.onopen = () => setConnected(true)
    socket.onclose = () => {
      console.debug('[SocialSync] websocket closed', { userId })
      setConnected(false)
    }
    socket.onerror = () => {
      console.debug('[SocialSync] websocket error', { userId })
      setConnected(false)
    }
    socket.onmessage = (message) => {
      try {
        onEventRef.current(JSON.parse(message.data) as SocketEvent)
      } catch {
        onEventRef.current({ event: 'error', payload: { message: 'Invalid websocket payload' } })
      }
    }

    return () => {
      socket.close()
      socketRef.current = null
    }
  }, [token, userId])

  const send = (event: string, payload: Record<string, unknown>) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ event, payload }))
    }
  }

  return { connected, send }
}
