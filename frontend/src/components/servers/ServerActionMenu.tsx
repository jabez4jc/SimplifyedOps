'use client'

import { useState } from 'react'
import { Play, Square, RotateCcw, MoreVertical, Shield, ShieldOff } from 'lucide-react'
import { Server } from '@/types'
import { serversApi } from '@/lib/api'
import toast from 'react-hot-toast'
import { useQueryClient } from '@tanstack/react-query'

interface Props {
  server: Server
}

export function ServerActionMenu({ server }: Props) {
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState<string | null>(null)
  const qc = useQueryClient()

  const doAction = async (action: string) => {
    setLoading(action)
    setOpen(false)
    try {
      await serversApi.action(server.id, action)
      toast.success(`${action} command sent to ${server.name}`)
      setTimeout(() => qc.invalidateQueries({ queryKey: ['servers'] }), 2000)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || `${action} failed`
      toast.error(msg)
    } finally {
      setLoading(null)
    }
  }

  const isRunning = server.status === 'running'
  const isStopped = server.status === 'stopped'
  const busy = loading !== null

  return (
    <div className="relative">
      <button
        onClick={() => setOpen(!open)}
        disabled={busy}
        className="p-1.5 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors disabled:opacity-50"
      >
        {busy ? (
          <svg className="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
        ) : (
          <MoreVertical className="w-4 h-4" />
        )}
      </button>

      {open && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setOpen(false)} />
          <div className="absolute right-0 top-full mt-1 w-44 bg-white rounded-xl shadow-lg border border-gray-200 py-1 z-20">
            {isStopped && (
              <button
                onClick={() => doAction('start')}
                className="w-full flex items-center gap-2 px-3 py-2 text-sm text-green-700 hover:bg-green-50 transition-colors"
              >
                <Play className="w-3.5 h-3.5" /> Start
              </button>
            )}
            {isRunning && (
              <>
                <button
                  onClick={() => doAction('stop')}
                  disabled={server.is_protected}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-red-700 hover:bg-red-50 transition-colors disabled:opacity-40"
                >
                  <Square className="w-3.5 h-3.5" /> Stop
                  {server.is_protected && <span className="ml-auto text-xs text-gray-400">protected</span>}
                </button>
                <button
                  onClick={() => doAction('restart')}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-orange-700 hover:bg-orange-50 transition-colors"
                >
                  <RotateCcw className="w-3.5 h-3.5" /> Restart
                </button>
              </>
            )}
          </div>
        </>
      )}
    </div>
  )
}
