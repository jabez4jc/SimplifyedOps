'use client'

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { schedulesApi } from '@/lib/api'
import { DashboardLayout } from '@/components/layout/DashboardLayout'
import { Header } from '@/components/layout/Header'
import { useState } from 'react'
import toast from 'react-hot-toast'
import { Plus, X, Clock, Calendar, Power, Server, Trash2, Edit2, ChevronRight } from 'lucide-react'
import { Schedule } from '@/types'
import Link from 'next/link'

const TIMEZONES = [
  'UTC', 'America/New_York', 'America/Chicago', 'America/Denver',
  'America/Los_Angeles', 'Europe/London', 'Europe/Paris', 'Asia/Tokyo',
  'Asia/Singapore', 'Australia/Sydney',
]

const ACTION_COLORS = {
  start: 'bg-green-50 text-green-700 border-green-200',
  stop: 'bg-red-50 text-red-700 border-red-200',
  restart: 'bg-orange-50 text-orange-700 border-orange-200',
}

export default function SchedulesPage() {
  const qc = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    name: '', description: '', action: 'stop', time_of_day: '18:00',
    timezone: 'UTC', run_on_weekdays: true, run_on_weekends: false,
    run_on_holidays: false, expires_at: '',
  })

  const { data, isLoading } = useQuery({
    queryKey: ['schedules'],
    queryFn: () => schedulesApi.list().then((r) => r.data),
  })

  const createMutation = useMutation({
    mutationFn: schedulesApi.create,
    onSuccess: () => {
      toast.success('Schedule created')
      setShowForm(false)
      qc.invalidateQueries({ queryKey: ['schedules'] })
      setForm({ name: '', description: '', action: 'stop', time_of_day: '18:00', timezone: 'UTC', run_on_weekdays: true, run_on_weekends: false, run_on_holidays: false, expires_at: '' })
    },
    onError: () => toast.error('Failed to create schedule'),
  })

  const deleteMutation = useMutation({
    mutationFn: schedulesApi.delete,
    onSuccess: () => {
      toast.success('Schedule deleted')
      qc.invalidateQueries({ queryKey: ['schedules'] })
    },
  })

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      schedulesApi.update(id, { is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['schedules'] }),
  })

  const schedules: Schedule[] = data?.items || []

  return (
    <DashboardLayout>
      <Header
        title="Schedules"
        subtitle="Automated start/stop/restart schedules for your servers"
        actions={
          <button onClick={() => setShowForm(true)} className="btn-primary btn-sm">
            <Plus className="w-3.5 h-3.5" /> New Schedule
          </button>
        }
      />
      <div className="flex-1 overflow-y-auto p-6">
        {isLoading ? (
          <div className="grid gap-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="card p-5 animate-pulse">
                <div className="h-5 bg-gray-100 rounded w-1/3 mb-3" />
                <div className="h-4 bg-gray-100 rounded w-1/2" />
              </div>
            ))}
          </div>
        ) : schedules.length === 0 ? (
          <div className="text-center py-16">
            <Clock className="w-12 h-12 text-gray-300 mx-auto mb-3" />
            <h3 className="text-lg font-medium text-gray-900 mb-1">No schedules yet</h3>
            <p className="text-gray-500 text-sm mb-4">Create reusable schedules to automate server start/stop actions</p>
            <button onClick={() => setShowForm(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> Create Schedule
            </button>
          </div>
        ) : (
          <div className="grid gap-4">
            {schedules.map((schedule) => (
              <div key={schedule.id} className="card p-5 hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-3">
                      <h3 className="font-semibold text-gray-900">{schedule.name}</h3>
                      <span className={`badge ${ACTION_COLORS[schedule.action]}`}>
                        <Power className="w-3 h-3" /> {schedule.action}
                      </span>
                      {!schedule.is_active && (
                        <span className="badge bg-gray-50 text-gray-400 border-gray-200">paused</span>
                      )}
                    </div>
                    {schedule.description && (
                      <p className="text-sm text-gray-500 mt-1">{schedule.description}</p>
                    )}
                    <div className="flex flex-wrap gap-4 mt-3 text-sm text-gray-600">
                      <span className="flex items-center gap-1.5">
                        <Clock className="w-3.5 h-3.5 text-gray-400" />
                        {schedule.time_of_day} {schedule.timezone}
                      </span>
                      <span className="flex items-center gap-1.5">
                        <Calendar className="w-3.5 h-3.5 text-gray-400" />
                        {[
                          schedule.run_on_weekdays && 'Weekdays',
                          schedule.run_on_weekends && 'Weekends',
                        ].filter(Boolean).join(', ') || 'No days'}
                      </span>
                      <span className="flex items-center gap-1.5">
                        <Server className="w-3.5 h-3.5 text-gray-400" />
                        {schedule.server_count} server{schedule.server_count !== 1 ? 's' : ''}
                      </span>
                      {schedule.next_run_at && (
                        <span className="text-brand-600 text-xs">
                          Next: {new Date(schedule.next_run_at).toLocaleString()}
                        </span>
                      )}
                      {schedule.expires_at && (
                        <span className="text-orange-600 text-xs">
                          Expires: {new Date(schedule.expires_at).toLocaleDateString()}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-2 ml-4">
                    <button
                      onClick={() => toggleMutation.mutate({ id: schedule.id, is_active: !schedule.is_active })}
                      className={`relative w-10 h-5 rounded-full transition-colors ${schedule.is_active ? 'bg-brand-500' : 'bg-gray-200'}`}
                      title={schedule.is_active ? 'Pause' : 'Enable'}
                    >
                      <span className={`absolute top-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform ${schedule.is_active ? 'translate-x-5' : 'translate-x-0.5'}`} />
                    </button>
                    <button
                      onClick={() => {
                        if (confirm(`Delete schedule "${schedule.name}"?`)) {
                          deleteMutation.mutate(schedule.id)
                        }
                      }}
                      className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Create schedule modal */}
      {showForm && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
          <div className="card w-full max-w-lg p-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-5">
              <h3 className="font-semibold text-gray-900 text-lg">New Schedule</h3>
              <button onClick={() => setShowForm(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="space-y-4">
              <div>
                <label className="label">Schedule Name *</label>
                <input value={form.name} onChange={(e) => setForm(f => ({ ...f, name: e.target.value }))} className="input" placeholder="Stop dev servers at night" />
              </div>
              <div>
                <label className="label">Description</label>
                <input value={form.description} onChange={(e) => setForm(f => ({ ...f, description: e.target.value }))} className="input" placeholder="Optional description" />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="label">Action *</label>
                  <select value={form.action} onChange={(e) => setForm(f => ({ ...f, action: e.target.value }))} className="input">
                    <option value="start">Start</option>
                    <option value="stop">Stop</option>
                    <option value="restart">Restart</option>
                  </select>
                </div>
                <div>
                  <label className="label">Time *</label>
                  <input type="time" value={form.time_of_day} onChange={(e) => setForm(f => ({ ...f, time_of_day: e.target.value }))} className="input" />
                </div>
              </div>
              <div>
                <label className="label">Timezone *</label>
                <select value={form.timezone} onChange={(e) => setForm(f => ({ ...f, timezone: e.target.value }))} className="input">
                  {TIMEZONES.map((tz) => <option key={tz} value={tz}>{tz}</option>)}
                </select>
              </div>
              <div>
                <label className="label">Run On</label>
                <div className="flex gap-4">
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input type="checkbox" checked={form.run_on_weekdays} onChange={(e) => setForm(f => ({ ...f, run_on_weekdays: e.target.checked }))} className="rounded border-gray-300 text-brand-600 focus:ring-brand-500" />
                    Weekdays
                  </label>
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input type="checkbox" checked={form.run_on_weekends} onChange={(e) => setForm(f => ({ ...f, run_on_weekends: e.target.checked }))} className="rounded border-gray-300 text-brand-600 focus:ring-brand-500" />
                    Weekends
                  </label>
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input type="checkbox" checked={form.run_on_holidays} onChange={(e) => setForm(f => ({ ...f, run_on_holidays: e.target.checked }))} className="rounded border-gray-300 text-brand-600 focus:ring-brand-500" />
                    Holidays
                  </label>
                </div>
              </div>
              <div>
                <label className="label">Expires At (optional)</label>
                <input type="datetime-local" value={form.expires_at} onChange={(e) => setForm(f => ({ ...f, expires_at: e.target.value }))} className="input" />
              </div>
              <div className="flex gap-3 pt-2">
                <button onClick={() => setShowForm(false)} className="btn-secondary flex-1">Cancel</button>
                <button
                  onClick={() => createMutation.mutate({
                    ...form,
                    expires_at: form.expires_at ? new Date(form.expires_at).toISOString() : undefined,
                    server_ids: [],
                  })}
                  disabled={!form.name || createMutation.isPending}
                  className="btn-primary flex-1"
                >
                  {createMutation.isPending ? 'Creating…' : 'Create Schedule'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  )
}
