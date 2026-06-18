'use client'

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { serversApi } from '@/lib/api'
import { DashboardLayout } from '@/components/layout/DashboardLayout'
import { Header } from '@/components/layout/Header'
import { StatusBadge } from '@/components/servers/StatusBadge'
import { ProviderBadge } from '@/components/servers/ProviderBadge'
import { ServerActionMenu } from '@/components/servers/ServerActionMenu'
import { formatCurrency, formatRelativeTime } from '@/lib/utils'
import { Search, RefreshCw, Play, Square, RotateCcw, Filter, Shield } from 'lucide-react'
import { useServerSelection } from '@/lib/store'
import toast from 'react-hot-toast'
import Link from 'next/link'
import { Server } from '@/types'

const PROVIDERS = ['aws_ec2', 'aws_lightsail', 'gcp', 'azure', 'linode']
const STATUSES = ['running', 'stopped', 'pending', 'stopping', 'starting', 'rebooting']
const ENVIRONMENTS = ['production', 'staging', 'development', 'testing', 'other']

export default function ServersPage() {
  const qc = useQueryClient()
  const { selectedIds, toggleSelect, selectAll, clearSelection } = useServerSelection()
  const [search, setSearch] = useState('')
  const [filterProvider, setFilterProvider] = useState('')
  const [filterStatus, setFilterStatus] = useState('')
  const [filterEnv, setFilterEnv] = useState('')
  const [page, setPage] = useState(1)

  const { data, isLoading, refetch, isFetching } = useQuery({
    queryKey: ['servers', { search, filterProvider, filterStatus, filterEnv, page }],
    queryFn: () => serversApi.list({
      search: search || undefined,
      provider: filterProvider || undefined,
      status: filterStatus || undefined,
      environment: filterEnv || undefined,
      page,
      page_size: 50,
    }).then((r) => r.data),
    refetchInterval: 30_000,
  })

  const bulkMutation = useMutation({
    mutationFn: ({ action }: { action: string }) =>
      serversApi.bulkAction(Array.from(selectedIds), action),
    onSuccess: (_, { action }) => {
      toast.success(`${action} dispatched to ${selectedIds.size} servers`)
      clearSelection()
      setTimeout(() => qc.invalidateQueries({ queryKey: ['servers'] }), 2000)
    },
    onError: () => toast.error('Bulk action failed'),
  })

  const servers = data?.items || []
  const total = data?.total || 0

  const allPageSelected = servers.length > 0 && servers.every((s: Server) => selectedIds.has(s.id))

  return (
    <DashboardLayout>
      <Header
        title="Servers"
        subtitle={`${total} servers across all providers`}
        actions={
          <button
            onClick={() => refetch()}
            disabled={isFetching}
            className="btn-secondary btn-sm"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? 'animate-spin' : ''}`} />
            Sync
          </button>
        }
      />

      <div className="flex-1 overflow-y-auto p-6">
        {/* Filters */}
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="relative flex-1 min-w-[200px] max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1) }}
              placeholder="Search name, IP, instance ID…"
              className="input pl-9"
            />
          </div>
          <select value={filterProvider} onChange={(e) => { setFilterProvider(e.target.value); setPage(1) }} className="input w-auto">
            <option value="">All Providers</option>
            {PROVIDERS.map((p) => <option key={p} value={p}>{p.replace('_', ' ').toUpperCase()}</option>)}
          </select>
          <select value={filterStatus} onChange={(e) => { setFilterStatus(e.target.value); setPage(1) }} className="input w-auto">
            <option value="">All Statuses</option>
            {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select value={filterEnv} onChange={(e) => { setFilterEnv(e.target.value); setPage(1) }} className="input w-auto">
            <option value="">All Environments</option>
            {ENVIRONMENTS.map((e) => <option key={e} value={e}>{e}</option>)}
          </select>
        </div>

        {/* Bulk action bar */}
        {selectedIds.size > 0 && (
          <div className="flex items-center gap-3 mb-4 px-4 py-3 bg-brand-50 border border-brand-200 rounded-xl">
            <span className="text-sm font-medium text-brand-800">{selectedIds.size} selected</span>
            <div className="flex gap-2 ml-auto">
              <button
                onClick={() => bulkMutation.mutate({ action: 'start' })}
                className="btn-secondary btn-sm text-green-700"
              >
                <Play className="w-3.5 h-3.5" /> Start All
              </button>
              <button
                onClick={() => bulkMutation.mutate({ action: 'stop' })}
                className="btn-secondary btn-sm text-red-700"
              >
                <Square className="w-3.5 h-3.5" /> Stop All
              </button>
              <button
                onClick={() => bulkMutation.mutate({ action: 'restart' })}
                className="btn-secondary btn-sm text-orange-700"
              >
                <RotateCcw className="w-3.5 h-3.5" /> Restart All
              </button>
              <button onClick={clearSelection} className="btn-secondary btn-sm">Clear</button>
            </div>
          </div>
        )}

        {/* Table */}
        <div className="card overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-200">
                <th className="w-10 px-4 py-3">
                  <input
                    type="checkbox"
                    checked={allPageSelected}
                    onChange={() => allPageSelected ? clearSelection() : selectAll(servers.map((s: Server) => s.id))}
                    className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                  />
                </th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">Name</th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">Provider</th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">Region</th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">Status</th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">IP</th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">Type</th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">Cost/mo</th>
                <th className="px-4 py-3 text-left font-medium text-gray-600">Synced</th>
                <th className="w-10 px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {isLoading ? (
                Array.from({ length: 8 }).map((_, i) => (
                  <tr key={i}>
                    {Array.from({ length: 10 }).map((_, j) => (
                      <td key={j} className="px-4 py-3">
                        <div className="h-4 bg-gray-100 rounded animate-pulse" />
                      </td>
                    ))}
                  </tr>
                ))
              ) : servers.length === 0 ? (
                <tr>
                  <td colSpan={10} className="px-4 py-12 text-center text-gray-400">
                    No servers found. Try adjusting your filters or add cloud credentials.
                  </td>
                </tr>
              ) : (
                servers.map((server: Server) => (
                  <tr
                    key={server.id}
                    className={`hover:bg-gray-50 transition-colors ${selectedIds.has(server.id) ? 'bg-brand-50' : ''}`}
                  >
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={selectedIds.has(server.id)}
                        onChange={() => toggleSelect(server.id)}
                        className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5">
                        <Link href={`/servers/${server.id}`} className="font-medium text-gray-900 hover:text-brand-600">
                          {server.display_name || server.name}
                        </Link>
                        {server.is_protected && <Shield className="w-3.5 h-3.5 text-yellow-500" title="Protected" />}
                        {server.is_idle && <span className="badge bg-orange-50 text-orange-700 border-orange-200 text-xs">idle</span>}
                      </div>
                      {server.environment && (
                        <p className="text-xs text-gray-400 mt-0.5">{server.environment}</p>
                      )}
                    </td>
                    <td className="px-4 py-3"><ProviderBadge provider={server.provider} /></td>
                    <td className="px-4 py-3 text-gray-600">{server.region}</td>
                    <td className="px-4 py-3"><StatusBadge status={server.status} size="sm" /></td>
                    <td className="px-4 py-3 font-mono text-xs text-gray-600">
                      {server.public_ip || server.private_ip || '—'}
                    </td>
                    <td className="px-4 py-3 text-gray-600">{server.instance_type || '—'}</td>
                    <td className="px-4 py-3 font-medium text-gray-900">
                      {formatCurrency(server.monthly_cost_estimate)}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-400">
                      {server.last_synced_at ? formatRelativeTime(server.last_synced_at) : '—'}
                    </td>
                    <td className="px-4 py-3">
                      <ServerActionMenu server={server} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>

          {/* Pagination */}
          {total > 50 && (
            <div className="flex items-center justify-between px-4 py-3 border-t border-gray-100">
              <p className="text-sm text-gray-500">
                Showing {((page - 1) * 50) + 1}–{Math.min(page * 50, total)} of {total}
              </p>
              <div className="flex gap-2">
                <button
                  disabled={page === 1}
                  onClick={() => setPage(p => p - 1)}
                  className="btn-secondary btn-sm"
                >Previous</button>
                <button
                  disabled={page * 50 >= total}
                  onClick={() => setPage(p => p + 1)}
                  className="btn-secondary btn-sm"
                >Next</button>
              </div>
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  )
}
