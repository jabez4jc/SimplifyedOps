'use client'

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { costsApi } from '@/lib/api'
import { DashboardLayout } from '@/components/layout/DashboardLayout'
import { Header } from '@/components/layout/Header'
import { formatCurrency } from '@/lib/utils'
import { useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  LineChart, Line, CartesianGrid, Legend, PieChart, Pie, Cell
} from 'recharts'
import { TrendingDown, AlertTriangle, DollarSign, Zap, Plus, X } from 'lucide-react'
import toast from 'react-hot-toast'
import { PROVIDER_COLORS } from '@/lib/utils'

function SavingsCard({ label, value, icon: Icon, color, sub }: {
  label: string; value: string; icon: React.ElementType; color: string; sub?: string
}) {
  return (
    <div className="card p-5">
      <div className="flex justify-between items-start">
        <div>
          <p className="text-sm text-gray-500 font-medium">{label}</p>
          <p className="text-2xl font-bold text-gray-900 mt-1">{value}</p>
          {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
        </div>
        <div className={`w-10 h-10 rounded-xl flex items-center justify-center ${color}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </div>
  )
}

export default function CostsPage() {
  const qc = useQueryClient()
  const [showBudgetForm, setShowBudgetForm] = useState(false)
  const [budgetForm, setBudgetForm] = useState({ name: '', monthly_budget: '', alert_threshold_pct: '80', provider: '' })

  const { data: summary } = useQuery({
    queryKey: ['costs', 'summary'],
    queryFn: () => costsApi.summary().then((r) => r.data),
    refetchInterval: 300_000,
  })

  const { data: trends } = useQuery({
    queryKey: ['costs', 'trends', 30],
    queryFn: () => costsApi.trends(30).then((r) => r.data),
  })

  const { data: budgetAlerts } = useQuery({
    queryKey: ['costs', 'budget-alerts'],
    queryFn: () => costsApi.budgetAlerts().then((r) => r.data),
  })

  const { data: rightsizing } = useQuery({
    queryKey: ['costs', 'rightsizing'],
    queryFn: () => costsApi.rightsizing().then((r) => r.data),
  })

  const { data: anomalies } = useQuery({
    queryKey: ['costs', 'anomalies'],
    queryFn: () => costsApi.anomalies().then((r) => r.data),
  })

  const createAlert = useMutation({
    mutationFn: costsApi.createBudgetAlert,
    onSuccess: () => {
      toast.success('Budget alert created')
      setShowBudgetForm(false)
      qc.invalidateQueries({ queryKey: ['costs', 'budget-alerts'] })
    },
    onError: () => toast.error('Failed to create alert'),
  })

  // Aggregate trends by date across providers
  const trendByDate: Record<string, number> = {}
  ;(trends || []).forEach((t: { date: string; amount: number }) => {
    trendByDate[t.date] = (trendByDate[t.date] || 0) + t.amount
  })
  const chartData = Object.entries(trendByDate)
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, amount]) => ({ date, amount }))
    .slice(-30)

  // Provider pie
  const pieData = Object.entries(summary?.by_provider || {}).map(([provider, amount]) => ({
    name: provider.replace('_', ' ').toUpperCase(),
    value: amount as number,
    color: PROVIDER_COLORS[provider as keyof typeof PROVIDER_COLORS] || '#6b7280',
  }))

  return (
    <DashboardLayout>
      <Header
        title="Cost Analytics"
        subtitle="Spend analysis, forecasts, and optimization recommendations"
        actions={
          <button onClick={() => setShowBudgetForm(true)} className="btn-primary btn-sm">
            <Plus className="w-3.5 h-3.5" /> Budget Alert
          </button>
        }
      />
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* Summary cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <SavingsCard icon={DollarSign} label="Month-to-Date" value={formatCurrency(summary?.total_current_month || 0)} sub={`${formatCurrency(summary?.total_daily_avg || 0)}/day avg`} color="bg-green-50 text-green-600" />
          <SavingsCard icon={TrendingDown} label="30-Day Forecast" value={formatCurrency(summary?.total_forecast_month || 0)} color="bg-blue-50 text-blue-600" />
          <SavingsCard icon={AlertTriangle} label="Idle Server Cost" value={formatCurrency(summary?.idle_cost || 0)} sub="Potential waste" color="bg-orange-50 text-orange-600" />
          <SavingsCard icon={Zap} label="Potential Savings" value={formatCurrency(summary?.potential_savings || 0)} sub="From rightsizing" color="bg-purple-50 text-purple-600" />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Trend chart */}
          <div className="lg:col-span-2 card p-5">
            <h3 className="font-semibold text-gray-900 mb-4">Daily Spend (Last 30 Days)</h3>
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={chartData} margin={{ top: 5, right: 10, bottom: 0, left: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fontSize: 10 }} tickFormatter={(v) => `$${v}`} width={45} />
                  <Tooltip formatter={(v: number) => [formatCurrency(v), 'Cost']} labelFormatter={(l) => `Date: ${l}`} />
                  <Bar dataKey="amount" fill="#0ea5e9" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[220px] flex items-center justify-center text-gray-400 text-sm">No cost data yet</div>
            )}
          </div>

          {/* Provider breakdown */}
          <div className="card p-5">
            <h3 className="font-semibold text-gray-900 mb-4">By Provider</h3>
            {pieData.length > 0 ? (
              <>
                <ResponsiveContainer width="100%" height={180}>
                  <PieChart>
                    <Pie data={pieData} cx="50%" cy="45%" outerRadius={65} dataKey="value">
                      {pieData.map((entry, i) => <Cell key={i} fill={entry.color} />)}
                    </Pie>
                    <Tooltip formatter={(v: number) => formatCurrency(v)} />
                  </PieChart>
                </ResponsiveContainer>
                <div className="space-y-2 mt-2">
                  {pieData.map((p) => (
                    <div key={p.name} className="flex items-center justify-between text-sm">
                      <div className="flex items-center gap-2">
                        <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: p.color }} />
                        <span className="text-gray-600">{p.name}</span>
                      </div>
                      <span className="font-medium">{formatCurrency(p.value)}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="h-[180px] flex items-center justify-center text-gray-400 text-sm">No data</div>
            )}
          </div>
        </div>

        {/* Rightsizing recommendations */}
        {rightsizing && rightsizing.length > 0 && (
          <div className="card">
            <div className="px-5 py-4 border-b border-gray-100">
              <h3 className="font-semibold text-gray-900">Rightsizing Recommendations</h3>
              <p className="text-sm text-gray-500 mt-0.5">Instances that appear over-provisioned based on 14-day avg utilization</p>
            </div>
            <div className="divide-y divide-gray-50">
              {rightsizing.map((rec: any) => (
                <div key={rec.id} className="flex items-center gap-4 px-5 py-3">
                  <div className="flex-1">
                    <p className="text-sm font-medium text-gray-900">{rec.server_name}</p>
                    <p className="text-xs text-gray-400 mt-0.5">
                      {rec.current_instance_type} → {rec.recommended_instance_type} · avg CPU {rec.avg_cpu_utilization?.toFixed(1)}%
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-green-600">Save {formatCurrency(rec.estimated_monthly_savings || 0)}/mo</p>
                    <p className="text-xs text-gray-400">{formatCurrency(rec.current_monthly_cost || 0)} → {formatCurrency(rec.recommended_monthly_cost || 0)}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Cost anomalies */}
        {anomalies && anomalies.length > 0 && (
          <div className="card">
            <div className="px-5 py-4 border-b border-gray-100">
              <h3 className="font-semibold text-gray-900 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-orange-500" /> Cost Anomalies
              </h3>
            </div>
            <div className="divide-y divide-gray-50">
              {anomalies.map((a: any) => (
                <div key={a.id} className="flex items-center gap-4 px-5 py-3">
                  <div className="flex-1">
                    <p className="text-sm text-gray-900">{a.description || 'Unusual cost spike detected'}</p>
                    <p className="text-xs text-gray-400 mt-0.5">
                      {a.provider} · detected {new Date(a.detected_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-red-600">{formatCurrency(a.actual_cost)}</p>
                    <p className="text-xs text-gray-400">expected {formatCurrency(a.expected_cost)}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Budget alerts */}
        <div className="card">
          <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
            <h3 className="font-semibold text-gray-900">Budget Alerts</h3>
          </div>
          {budgetAlerts && budgetAlerts.length > 0 ? (
            <div className="divide-y divide-gray-50">
              {budgetAlerts.map((alert: any) => (
                <div key={alert.id} className="flex items-center gap-4 px-5 py-3">
                  <div className="flex-1">
                    <p className="text-sm font-medium text-gray-900">{alert.name}</p>
                    <p className="text-xs text-gray-400 mt-0.5">
                      {alert.provider || 'All providers'} · Threshold: {alert.alert_threshold_pct}% of {formatCurrency(alert.monthly_budget)}
                    </p>
                  </div>
                  {alert.last_triggered_at && (
                    <span className="badge bg-red-50 text-red-700 border-red-200">triggered</span>
                  )}
                  <span className={`badge ${alert.is_active ? 'bg-green-50 text-green-700 border-green-200' : 'bg-gray-50 text-gray-500 border-gray-200'}`}>
                    {alert.is_active ? 'active' : 'disabled'}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="px-5 py-8 text-center text-gray-400 text-sm">No budget alerts configured</div>
          )}
        </div>
      </div>

      {/* Budget alert modal */}
      {showBudgetForm && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
          <div className="card w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-5">
              <h3 className="font-semibold text-gray-900">Create Budget Alert</h3>
              <button onClick={() => setShowBudgetForm(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="space-y-4">
              <div>
                <label className="label">Alert Name</label>
                <input value={budgetForm.name} onChange={(e) => setBudgetForm(f => ({ ...f, name: e.target.value }))} className="input" placeholder="Monthly AWS Budget" />
              </div>
              <div>
                <label className="label">Provider (optional)</label>
                <select value={budgetForm.provider} onChange={(e) => setBudgetForm(f => ({ ...f, provider: e.target.value }))} className="input">
                  <option value="">All Providers</option>
                  <option value="aws_ec2">AWS EC2</option>
                  <option value="gcp">GCP</option>
                  <option value="azure">Azure</option>
                  <option value="linode">Linode</option>
                </select>
              </div>
              <div>
                <label className="label">Monthly Budget ($)</label>
                <input type="number" value={budgetForm.monthly_budget} onChange={(e) => setBudgetForm(f => ({ ...f, monthly_budget: e.target.value }))} className="input" placeholder="1000" />
              </div>
              <div>
                <label className="label">Alert Threshold (%)</label>
                <input type="number" value={budgetForm.alert_threshold_pct} onChange={(e) => setBudgetForm(f => ({ ...f, alert_threshold_pct: e.target.value }))} className="input" min="1" max="100" />
              </div>
              <div className="flex gap-3 pt-2">
                <button onClick={() => setShowBudgetForm(false)} className="btn-secondary flex-1">Cancel</button>
                <button
                  onClick={() => createAlert.mutate({
                    name: budgetForm.name,
                    provider: budgetForm.provider || undefined,
                    monthly_budget: parseFloat(budgetForm.monthly_budget),
                    alert_threshold_pct: parseFloat(budgetForm.alert_threshold_pct),
                  })}
                  disabled={!budgetForm.name || !budgetForm.monthly_budget}
                  className="btn-primary flex-1"
                >
                  Create Alert
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  )
}
