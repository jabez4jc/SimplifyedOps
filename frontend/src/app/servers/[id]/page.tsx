'use client'

import { useQuery } from '@tanstack/react-query'
import { serversApi } from '@/lib/api'
import { DashboardLayout } from '@/components/layout/DashboardLayout'
import { Header } from '@/components/layout/Header'
import { StatusBadge } from '@/components/servers/StatusBadge'
import { ProviderBadge } from '@/components/servers/ProviderBadge'
import { ServerActionMenu } from '@/components/servers/ServerActionMenu'
import { formatCurrency, formatRelativeTime } from '@/lib/utils'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { ArrowLeft, Shield, Cpu, MemoryStick, HardDrive, Network, Tag } from 'lucide-react'
import Link from 'next/link'
import { notFound } from 'next/navigation'

export default function ServerDetailPage({ params }: { params: { id: string } }) {
  const { data: server, isLoading } = useQuery({
    queryKey: ['server', params.id],
    queryFn: () => serversApi.get(params.id).then((r) => r.data),
    refetchInterval: 30_000,
  })

  const { data: metrics } = useQuery({
    queryKey: ['server-metrics', params.id],
    queryFn: () => serversApi.metrics(params.id).then((r) => r.data),
    refetchInterval: 60_000,
    enabled: !!server,
  })

  if (isLoading) {
    return (
      <DashboardLayout>
        <div className="flex-1 flex items-center justify-center">
          <div className="animate-spin w-8 h-8 border-2 border-brand-500 border-t-transparent rounded-full" />
        </div>
      </DashboardLayout>
    )
  }

  if (!server) return notFound()

  return (
    <DashboardLayout>
      <Header
        title={server.display_name || server.name}
        subtitle={`${server.provider_instance_id} · ${server.region}`}
        actions={<ServerActionMenu server={server} />}
      />
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        <Link href="/servers" className="inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
          <ArrowLeft className="w-4 h-4" /> Back to servers
        </Link>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main info */}
          <div className="lg:col-span-2 space-y-4">
            <div className="card p-5">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <ProviderBadge provider={server.provider} />
                  <StatusBadge status={server.status} />
                  {server.is_protected && (
                    <span className="badge bg-yellow-50 text-yellow-700 border-yellow-200">
                      <Shield className="w-3 h-3" /> Protected
                    </span>
                  )}
                </div>
                <span className="text-lg font-bold text-gray-900">{formatCurrency(server.monthly_cost_estimate)}/mo</span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-sm">
                {[
                  ['Instance ID', server.provider_instance_id],
                  ['Region', server.region],
                  ['AZ', server.availability_zone || '—'],
                  ['Instance Type', server.instance_type || '—'],
                  ['Public IP', server.public_ip || '—'],
                  ['Private IP', server.private_ip || '—'],
                  ['vCPUs', server.vcpus?.toString() || '—'],
                  ['RAM', server.ram_gb ? `${server.ram_gb} GB` : '—'],
                  ['Disk', server.disk_gb ? `${server.disk_gb} GB` : '—'],
                  ['Environment', server.environment || '—'],
                  ['Owner', server.owner || '—'],
                  ['Team', server.team || '—'],
                  ['Hourly Cost', formatCurrency(server.hourly_cost)],
                  ['Idle', server.is_idle ? 'Yes' : 'No'],
                  ['Last Synced', server.last_synced_at ? formatRelativeTime(server.last_synced_at) : '—'],
                ].map(([label, value]) => (
                  <div key={label}>
                    <p className="text-gray-400 text-xs">{label}</p>
                    <p className="text-gray-900 font-medium mt-0.5 font-mono text-xs">{value}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Metrics chart */}
            {metrics && metrics.length > 0 && (
              <div className="card p-5">
                <h3 className="font-semibold text-gray-900 mb-4">CPU & Network Metrics</h3>
                <ResponsiveContainer width="100%" height={200}>
                  <LineChart data={metrics} margin={{ top: 5, right: 10, bottom: 0, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                    <XAxis dataKey="timestamp" tick={{ fontSize: 10 }} tickFormatter={(v) => v.slice(11, 16)} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip labelFormatter={(v) => `Time: ${String(v).slice(11, 16)}`} />
                    <Line type="monotone" dataKey="cpu_percent" stroke="#0ea5e9" dot={false} name="CPU %" strokeWidth={2} />
                    <Line type="monotone" dataKey="network_in_mbps" stroke="#10b981" dot={false} name="Net In" strokeWidth={1.5} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Tags */}
          <div className="space-y-4">
            <div className="card p-5">
              <h3 className="font-semibold text-gray-900 mb-3 flex items-center gap-2">
                <Tag className="w-4 h-4" /> Tags ({server.tags?.length || 0})
              </h3>
              {server.tags?.length > 0 ? (
                <div className="space-y-2">
                  {server.tags.map((tag: { key: string; value: string }, i: number) => (
                    <div key={i} className="flex items-start gap-2">
                      <span className="text-xs font-medium text-gray-500 bg-gray-100 px-2 py-0.5 rounded">{tag.key}</span>
                      <span className="text-xs text-gray-700 flex-1 break-all">{tag.value || '—'}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-gray-400">No tags</p>
              )}
            </div>

            <div className="card p-5">
              <h3 className="font-semibold text-gray-900 mb-3">Schedules</h3>
              <p className="text-sm text-gray-600">
                {server.schedule_count} schedule{server.schedule_count !== 1 ? 's' : ''} assigned
              </p>
              <Link href="/schedules" className="text-xs text-brand-600 hover:underline mt-1 inline-block">
                Manage schedules →
              </Link>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  )
}
