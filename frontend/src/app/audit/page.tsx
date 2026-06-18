'use client'

import { useQuery } from '@tanstack/react-query'
import { auditApi } from '@/lib/api'
import { DashboardLayout } from '@/components/layout/DashboardLayout'
import { Header } from '@/components/layout/Header'
import { useState } from 'react'
import { FileText, CheckCircle, XCircle, Search } from 'lucide-react'
import { AuditLog } from '@/types'

const ACTION_LABELS: Record<string, string> = {
  'server.start': 'Start Server',
  'server.stop': 'Stop Server',
  'server.restart': 'Restart Server',
  'server.bulk_action': 'Bulk Action',
  'schedule.create': 'Create Schedule',
  'schedule.update': 'Update Schedule',
  'schedule.delete': 'Delete Schedule',
  'schedule.execute': 'Execute Schedule',
  'credential.create': 'Add Credential',
  'credential.delete': 'Delete Credential',
  'user.login': 'User Login',
  'user.logout': 'User Logout',
  'idle.shutdown': 'Idle Shutdown',
  'budget_alert.trigger': 'Budget Alert',
}

const ACTION_COLOR: Record<string, string> = {
  'server.start': 'bg-green-50 text-green-700 border-green-200',
  'server.stop': 'bg-red-50 text-red-700 border-red-200',
  'server.restart': 'bg-orange-50 text-orange-700 border-orange-200',
  'user.login': 'bg-blue-50 text-blue-700 border-blue-200',
  'idle.shutdown': 'bg-yellow-50 text-yellow-700 border-yellow-200',
}

export default function AuditPage() {
  const [search, setSearch] = useState('')
  const [filterAction, setFilterAction] = useState('')
  const [days, setDays] = useState(7)
  const [page, setPage] = useState(1)

  const { data, isLoading } = useQuery({
    queryKey: ['audit', { filterAction, days, page }],
    queryFn: () => auditApi.list({
      action: filterAction || undefined,
      days,
      page,
      page_size: 50,
    }).then((r) => r.data),
    refetchInterval: 60_000,
  })

  const logs: AuditLog[] = data?.items || []
  const total = data?.total || 0

  const filtered = search
    ? logs.filter((l) =>
        l.resource_name?.toLowerCase().includes(search.toLowerCase()) ||
        l.user_email?.toLowerCase().includes(search.toLowerCase()) ||
        l.resource_id?.toLowerCase().includes(search.toLowerCase())
      )
    : logs

  return (
    <DashboardLayout>
      <Header
        title="Audit Log"
        subtitle="Immutable record of all actions performed in SimplifyedOps"
      />
      <div className="flex-1 overflow-y-auto p-6">
        {/* Filters */}
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="relative flex-1 min-w-[200px] max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter by name, email, resource…"
              className="input pl-9"
            />
          </div>
          <select value={filterAction} onChange={(e) => { setFilterAction(e.target.value); setPage(1) }} className="input w-auto">
            <option value="">All Actions</option>
            {Object.entries(ACTION_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
          <select value={days} onChange={(e) => { setDays(Number(e.target.value)); setPage(1) }} className="input w-auto">
            <option value={1}>Last 24h</option>
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
        </div>

        <div className="card overflow-hidden">
          <div className="px-5 py-3 bg-gray-50 border-b border-gray-100 flex items-center justify-between">
            <p className="text-sm text-gray-500">{total} events</p>
          </div>
          <div className="divide-y divide-gray-50">
            {isLoading ? (
              Array.from({ length: 8 }).map((_, i) => (
                <div key={i} className="flex gap-4 px-5 py-3 animate-pulse">
                  <div className="h-4 bg-gray-100 rounded w-24" />
                  <div className="h-4 bg-gray-100 rounded flex-1" />
                  <div className="h-4 bg-gray-100 rounded w-32" />
                </div>
              ))
            ) : filtered.length === 0 ? (
              <div className="px-5 py-12 text-center">
                <FileText className="w-10 h-10 text-gray-300 mx-auto mb-2" />
                <p className="text-gray-400 text-sm">No audit events found</p>
              </div>
            ) : (
              filtered.map((log) => (
                <div key={log.id} className="flex items-start gap-4 px-5 py-3 hover:bg-gray-50 transition-colors">
                  <div className="flex-shrink-0 mt-0.5">
                    {log.success === 'true' ? (
                      <CheckCircle className="w-4 h-4 text-green-500" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-500" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className={`badge text-xs ${ACTION_COLOR[log.action] || 'bg-gray-50 text-gray-600 border-gray-200'}`}>
                        {ACTION_LABELS[log.action] || log.action}
                      </span>
                      {log.resource_name && (
                        <span className="text-sm font-medium text-gray-900">{log.resource_name}</span>
                      )}
                    </div>
                    <div className="flex items-center gap-3 mt-1 text-xs text-gray-400">
                      {log.user_email && <span>{log.user_email}</span>}
                      {log.ip_address && <span>from {log.ip_address}</span>}
                      {log.error_message && (
                        <span className="text-red-500">{log.error_message}</span>
                      )}
                    </div>
                  </div>
                  <time className="text-xs text-gray-400 flex-shrink-0">
                    {new Date(log.created_at).toLocaleString()}
                  </time>
                </div>
              ))
            )}
          </div>

          {total > 50 && (
            <div className="flex items-center justify-between px-5 py-3 border-t border-gray-100">
              <p className="text-sm text-gray-500">Showing {((page - 1) * 50) + 1}–{Math.min(page * 50, total)} of {total}</p>
              <div className="flex gap-2">
                <button disabled={page === 1} onClick={() => setPage(p => p - 1)} className="btn-secondary btn-sm">Previous</button>
                <button disabled={page * 50 >= total} onClick={() => setPage(p => p + 1)} className="btn-secondary btn-sm">Next</button>
              </div>
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  )
}
