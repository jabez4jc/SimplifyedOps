'use client'

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { credentialsApi } from '@/lib/api'
import { DashboardLayout } from '@/components/layout/DashboardLayout'
import { Header } from '@/components/layout/Header'
import { useState } from 'react'
import toast from 'react-hot-toast'
import { Plus, X, CheckCircle, XCircle, RefreshCw, Trash2 } from 'lucide-react'
import { Credential } from '@/types'
import { formatRelativeTime } from '@/lib/utils'

interface CredentialFields {
  // AWS
  access_key_id?: string
  secret_access_key?: string
  // GCP
  project_id?: string
  service_account_key?: string
  // Azure
  tenant_id?: string
  client_id?: string
  client_secret?: string
  subscription_id?: string
  // Linode
  api_token?: string
}

const PROVIDER_FIELDS: Record<string, { key: keyof CredentialFields; label: string; type?: string }[]> = {
  aws_ec2: [
    { key: 'access_key_id', label: 'Access Key ID' },
    { key: 'secret_access_key', label: 'Secret Access Key', type: 'password' },
  ],
  aws_lightsail: [
    { key: 'access_key_id', label: 'Access Key ID' },
    { key: 'secret_access_key', label: 'Secret Access Key', type: 'password' },
  ],
  gcp: [
    { key: 'project_id', label: 'Project ID' },
    { key: 'service_account_key', label: 'Service Account Key JSON', type: 'textarea' },
  ],
  azure: [
    { key: 'tenant_id', label: 'Tenant ID' },
    { key: 'client_id', label: 'Client ID (App ID)' },
    { key: 'client_secret', label: 'Client Secret', type: 'password' },
    { key: 'subscription_id', label: 'Subscription ID' },
  ],
  linode: [
    { key: 'api_token', label: 'API Token', type: 'password' },
  ],
}

export default function SettingsPage() {
  const qc = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [credForm, setCredForm] = useState({
    name: '', provider: 'aws_ec2', account_id: '', account_alias: '', fields: {} as CredentialFields,
  })

  const { data: credentials, isLoading } = useQuery({
    queryKey: ['credentials'],
    queryFn: () => credentialsApi.list().then((r) => r.data),
  })

  const createMutation = useMutation({
    mutationFn: credentialsApi.create,
    onSuccess: () => {
      toast.success('Cloud credential added')
      setShowForm(false)
      qc.invalidateQueries({ queryKey: ['credentials'] })
      setCredForm({ name: '', provider: 'aws_ec2', account_id: '', account_alias: '', fields: {} })
    },
    onError: (err: any) => toast.error(err?.response?.data?.detail || 'Failed to add credential'),
  })

  const validateMutation = useMutation({
    mutationFn: credentialsApi.validate,
    onSuccess: (data) => {
      toast.success(data.data.valid ? 'Credentials are valid ✓' : 'Credential validation failed')
      qc.invalidateQueries({ queryKey: ['credentials'] })
    },
    onError: () => toast.error('Validation failed'),
  })

  const deleteMutation = useMutation({
    mutationFn: credentialsApi.delete,
    onSuccess: () => {
      toast.success('Credential removed')
      qc.invalidateQueries({ queryKey: ['credentials'] })
    },
  })

  const creds: Credential[] = credentials || []
  const providerFields = PROVIDER_FIELDS[credForm.provider] || []

  return (
    <DashboardLayout>
      <Header
        title="Settings"
        subtitle="Manage cloud credentials and account configuration"
        actions={
          <button onClick={() => setShowForm(true)} className="btn-primary btn-sm">
            <Plus className="w-3.5 h-3.5" /> Add Cloud Account
          </button>
        }
      />
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* Cloud credentials */}
        <div>
          <h2 className="text-base font-semibold text-gray-900 mb-3">Cloud Credentials</h2>
          <div className="card">
            {isLoading ? (
              <div className="p-5">
                {Array.from({ length: 3 }).map((_, i) => (
                  <div key={i} className="h-14 bg-gray-100 rounded animate-pulse mb-3" />
                ))}
              </div>
            ) : creds.length === 0 ? (
              <div className="px-5 py-12 text-center">
                <p className="text-gray-400 text-sm mb-3">No cloud credentials configured</p>
                <button onClick={() => setShowForm(true)} className="btn-primary btn-sm">
                  <Plus className="w-3.5 h-3.5" /> Add Cloud Account
                </button>
              </div>
            ) : (
              <div className="divide-y divide-gray-100">
                {creds.map((cred) => (
                  <div key={cred.id} className="flex items-center gap-4 px-5 py-4">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <p className="font-medium text-gray-900">{cred.name}</p>
                        <span className="badge bg-gray-50 text-gray-600 border-gray-200 text-xs">
                          {cred.provider.replace('_', ' ').toUpperCase()}
                        </span>
                        {cred.is_active ? (
                          <CheckCircle className="w-4 h-4 text-green-500" />
                        ) : (
                          <XCircle className="w-4 h-4 text-red-400" />
                        )}
                      </div>
                      <div className="flex items-center gap-3 mt-1 text-xs text-gray-400">
                        {cred.account_id && <span>Account: {cred.account_id}</span>}
                        {cred.last_sync && <span>Synced {formatRelativeTime(cred.last_sync)}</span>}
                        {cred.last_validated && <span>Validated {formatRelativeTime(cred.last_validated)}</span>}
                        {cred.sync_error && (
                          <span className="text-red-500 truncate max-w-xs">{cred.sync_error}</span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => validateMutation.mutate(cred.id)}
                        disabled={validateMutation.isPending}
                        className="btn-secondary btn-sm"
                        title="Validate credentials"
                      >
                        <RefreshCw className={`w-3.5 h-3.5 ${validateMutation.isPending ? 'animate-spin' : ''}`} />
                        Validate
                      </button>
                      <button
                        onClick={() => {
                          if (confirm(`Remove credential "${cred.name}"?`)) {
                            deleteMutation.mutate(cred.id)
                          }
                        }}
                        className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Add credential modal */}
      {showForm && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
          <div className="card w-full max-w-lg p-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-5">
              <h3 className="font-semibold text-gray-900 text-lg">Add Cloud Account</h3>
              <button onClick={() => setShowForm(false)} className="text-gray-400 hover:text-gray-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="space-y-4">
              <div>
                <label className="label">Name *</label>
                <input
                  value={credForm.name}
                  onChange={(e) => setCredForm(f => ({ ...f, name: e.target.value }))}
                  className="input"
                  placeholder="Production AWS"
                />
              </div>
              <div>
                <label className="label">Provider *</label>
                <select
                  value={credForm.provider}
                  onChange={(e) => setCredForm(f => ({ ...f, provider: e.target.value, fields: {} }))}
                  className="input"
                >
                  <option value="aws_ec2">AWS EC2</option>
                  <option value="aws_lightsail">AWS Lightsail</option>
                  <option value="gcp">Google Cloud Platform</option>
                  <option value="azure">Microsoft Azure</option>
                  <option value="linode">Linode / Akamai</option>
                </select>
              </div>
              <div>
                <label className="label">Account ID / Project ID (optional)</label>
                <input
                  value={credForm.account_id}
                  onChange={(e) => setCredForm(f => ({ ...f, account_id: e.target.value }))}
                  className="input"
                  placeholder="123456789012"
                />
              </div>

              {/* Dynamic fields based on provider */}
              {providerFields.map((field) => (
                <div key={field.key}>
                  <label className="label">{field.label} *</label>
                  {field.type === 'textarea' ? (
                    <textarea
                      value={(credForm.fields as Record<string, string>)[field.key] || ''}
                      onChange={(e) => setCredForm(f => ({ ...f, fields: { ...f.fields, [field.key]: e.target.value } }))}
                      className="input font-mono text-xs"
                      rows={6}
                      placeholder='{"type": "service_account", "project_id": "...", ...}'
                    />
                  ) : (
                    <input
                      type={field.type || 'text'}
                      value={(credForm.fields as Record<string, string>)[field.key] || ''}
                      onChange={(e) => setCredForm(f => ({ ...f, fields: { ...f.fields, [field.key]: e.target.value } }))}
                      className="input"
                    />
                  )}
                </div>
              ))}

              <div className="flex gap-3 pt-2">
                <button onClick={() => setShowForm(false)} className="btn-secondary flex-1">Cancel</button>
                <button
                  onClick={() => createMutation.mutate({
                    name: credForm.name,
                    provider: credForm.provider,
                    account_id: credForm.account_id || undefined,
                    credentials: credForm.provider === 'gcp'
                      ? { ...credForm.fields, service_account_key: (() => { try { return JSON.parse((credForm.fields as any).service_account_key || '{}') } catch { return (credForm.fields as any).service_account_key } })() }
                      : credForm.fields,
                  })}
                  disabled={!credForm.name || createMutation.isPending}
                  className="btn-primary flex-1"
                >
                  {createMutation.isPending ? 'Adding…' : 'Add Account'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  )
}
