'use client'

import { useQuery } from '@tanstack/react-query'
import { serversApi, costsApi } from '@/lib/api'
import { DashboardLayout } from '@/components/layout/DashboardLayout'
import { Header } from '@/components/layout/Header'
import { StatusBadge } from '@/components/servers/StatusBadge'
import { ProviderBadge } from '@/components/servers/ProviderBadge'
import { formatCurrency, formatRelativeTime, PROVIDER_COLORS } from '@/lib/utils'
import { Server, DollarSign, Activity, AlertTriangle, TrendingDown, Zap } from 'lucide-react'
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from 'recharts'
import Link from 'next/link'
import { CostTrend } from '@/types'

function StatCard({ icon: Icon, label, value, sub, color }: {
  icon: React.ElementType
  label: string
  value: string
  sub?: string
  color: string
}) {
  return (
    <div className="card p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-gray-500 font-medium">{label}</p>
          <p className="text-2xl font-bold text-gray-900 mt-1">{value}</p>
          {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
        </div>
        <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${color}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const { data: serversData } = useQuery({
    queryKey: ['servers', 'dashboard'],
    queryFn: () => serversApi.list({ page_size: 200 }).then((r) => r.data),
    refetchInterval: 60_000,
  })

  const { data: costSummary } = useQuery({
    queryKey: ['costs', 'summary'],
    queryFn: () => costsApi.summary().then((r) => r.data),
    refetchInterval: 300_000,
  })

  const { data: trendsData } = useQuery({
    queryKey: ['costs', 'trends', 30],
    queryFn: () => costsApi.trends(30).then((r) => r.data),
  })

  const servers = serversData?.items || []
  const running = servers.filter((s: { status: string }) => s.status === 'running').length
  const stopped = servers.filter((s: { status: string }) => s.status === 'stopped').length
  const idle = servers.filter((s: { is_idle: boolean }) => s.is_idle).length
  const unhealthy = servers.filter((s: { is_healthy: boolean | null }) => s.is_healthy === false).length

  // Provider distribution for pie chart
  const providerCounts: Record<string, number> = {}
  servers.forEach((s: { provider: string }) => {
    providerCounts[s.provider] = (providerCounts[s.provider] || 0) + 1
  })
  const pieData = Object.entries(providerCounts).map(([provider, count]) => ({
    name: provider.replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase()),
    value: count,
    color: PROVIDER_COLORS[provider as keyof typeof PROVIDER_COLORS] || '#6b7280',
  }))

  // Aggregate cost trends by date
  const trendByDate: Record<string, number> = {}
  ;(trendsData || []).forEach((t: CostTrend) => {
    trendByDate[t.date] = (trendByDate[t.date] || 0) + t.amount
  })
  const chartData = Object.entries(trendByDate).map(([date, amount]) => ({ date, amount })).slice(-14)

  const recentServers = [...servers]
    .filter((s: { status: string }) => s.status !== 'terminated')
    .sort((a: { updated_at?: string }, b: { updated_at?: string }) =>
      new Date(b.updated_at || 0).getTime() - new Date(a.updated_at || 0).getTime()
    )
    .slice(0, 6)

  return (
    <DashboardLayout>
      <Header
        title="Dashboard"
        subtitle="Overview of your multi-cloud infrastructure"
      />
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* Stats row */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            icon={Server}
            label="Total Servers"
            value={String(servers.length)}
            sub={`${running} running · ${stopped} stopped`}
            color="bg-blue-50 text-blue-600"
          />
          <StatCard
            icon={DollarSign}
            label="Month-to-Date Cost"
            value={formatCurrency(costSummary?.total_current_month || 0)}
            sub={`Forecast: ${formatCurrency(costSummary?.total_forecast_month || 0)}`}
            color="bg-green-50 text-green-600"
          />
          <StatCard
            icon={TrendingDown}
            label="Potential Savings"
            value={formatCurrency(costSummary?.potential_savings || 0)}
            sub="From rightsizing"
            color="bg-purple-50 text-purple-600"
          />
          <StatCard
            icon={AlertTriangle}
            label="Needs Attention"
            value={String(idle + unhealthy)}
            sub={`${idle} idle · ${unhealthy} unhealthy`}
            color={idle + unhealthy > 0 ? 'bg-red-50 text-red-600' : 'bg-gray-50 text-gray-400'}
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Cost trend chart */}
          <div className="lg:col-span-2 card p-5">
            <h3 className="font-semibold text-gray-900 mb-4">Cost Trend (Last 14 Days)</h3>
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height={200}>
                <AreaChart data={chartData} margin={{ top: 5, right: 10, bottom: 0, left: 0 }}>
                  <defs>
                    <linearGradient id="costGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0ea5e9" stopOpacity={0.2} />
                      <stop offset="95%" stopColor="#0ea5e9" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `$${v}`} width={45} />
                  <Tooltip formatter={(v: number) => formatCurrency(v)} labelFormatter={(l) => `Date: ${l}`} />
                  <Area type="monotone" dataKey="amount" stroke="#0ea5e9" fill="url(#costGrad)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[200px] flex items-center justify-center text-gray-400 text-sm">No cost data yet</div>
            )}
          </div>

          {/* Provider distribution */}
          <div className="card p-5">
            <h3 className="font-semibold text-gray-900 mb-4">By Provider</h3>
            {pieData.length > 0 ? (
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie data={pieData} cx="50%" cy="45%" outerRadius={65} dataKey="value" label={({ name, value }) => `${value}`}>
                    {pieData.map((entry, index) => (
                      <Cell key={index} fill={entry.color} />
                    ))}
                  </Pie>
                  <Legend iconSize={10} formatter={(value) => <span className="text-xs text-gray-600">{value}</span>} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[200px] flex items-center justify-center text-gray-400 text-sm">No servers yet</div>
            )}
          </div>
        </div>

        {/* Cost summary cards */}
        {costSummary && (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {Object.entries(costSummary.by_provider).map(([provider, amount]) => (
              <div key={provider} className="card p-4">
                <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">{provider.replace('_', ' ')}</p>
                <p className="text-lg font-bold text-gray-900 mt-1">{formatCurrency(amount as number)}</p>
                <p className="text-xs text-gray-400 mt-0.5">this month</p>
              </div>
            ))}
          </div>
        )}

        {/* Recent servers */}
        <div className="card">
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
            <h3 className="font-semibold text-gray-900">Recent Servers</h3>
            <Link href="/servers" className="text-sm text-brand-600 hover:text-brand-700 font-medium">
              View all →
            </Link>
          </div>
          <div className="divide-y divide-gray-50">
            {recentServers.map((server: any) => (
              <div key={server.id} className="flex items-center gap-4 px-5 py-3">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <Link href={`/servers/${server.id}`} className="text-sm font-medium text-gray-900 hover:text-brand-600 truncate">
                      {server.display_name || server.name}
                    </Link>
                    {server.is_protected && <span className="badge bg-yellow-50 text-yellow-700 border-yellow-200 text-xs">protected</span>}
                    {server.is_idle && <span className="badge bg-orange-50 text-orange-700 border-orange-200 text-xs">idle</span>}
                  </div>
                  <p className="text-xs text-gray-400 mt-0.5">{server.region} · {server.instance_type || 'unknown type'}</p>
                </div>
                <ProviderBadge provider={server.provider} />
                <StatusBadge status={server.status} size="sm" />
                <span className="text-sm text-gray-600 font-medium w-20 text-right">
                  {formatCurrency(server.monthly_cost_estimate)}/mo
                </span>
              </div>
            ))}
            {recentServers.length === 0 && (
              <div className="px-5 py-8 text-center text-gray-400 text-sm">
                No servers synced yet. Add cloud credentials in Settings.
              </div>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  )
}
