export type Provider = 'aws_ec2' | 'aws_lightsail' | 'gcp' | 'azure' | 'linode'
export type ServerStatus = 'running' | 'stopped' | 'pending' | 'stopping' | 'starting' | 'rebooting' | 'terminated' | 'unknown'
export type Environment = 'production' | 'staging' | 'development' | 'testing' | 'other'
export type ScheduleAction = 'start' | 'stop' | 'restart'

export interface ServerTag {
  key: string
  value: string
}

export interface Server {
  id: string
  provider: Provider
  provider_instance_id: string
  region: string
  availability_zone?: string
  name: string
  display_name?: string
  environment?: Environment
  owner?: string
  team?: string
  status: ServerStatus
  public_ip?: string
  private_ip?: string
  instance_type?: string
  vcpus?: number
  ram_gb?: number
  disk_gb?: number
  hourly_cost: number
  monthly_cost_estimate: number
  is_healthy?: boolean
  is_protected: boolean
  is_idle: boolean
  idle_shutdown_enabled: boolean
  tags: ServerTag[]
  schedule_count: number
  last_synced_at?: string
  updated_at?: string
}

export interface PaginatedResponse<T> {
  total: number
  page: number
  page_size: number
  items: T[]
}

export interface Schedule {
  id: string
  name: string
  description?: string
  action: ScheduleAction
  time_of_day: string
  timezone: string
  is_active: boolean
  run_on_weekdays: boolean
  run_on_weekends: boolean
  run_on_holidays: boolean
  expires_at?: string
  server_count: number
  next_run_at?: string
  last_run_at?: string
  created_at: string
}

export interface CostSummary {
  total_current_month: number
  total_forecast_month: number
  total_daily_avg: number
  idle_cost: number
  automation_savings: number
  potential_savings: number
  by_provider: Record<string, number>
  by_environment: Record<string, number>
  currency: string
}

export interface CostTrend {
  date: string
  amount: number
  provider?: string
}

export interface BudgetAlert {
  id: string
  name: string
  provider?: string
  monthly_budget: number
  alert_threshold_pct: number
  is_active: boolean
  last_triggered_at?: string
  last_amount?: number
  last_severity?: string
}

export interface RightsizingRecommendation {
  id: string
  server_id: string
  server_name?: string
  current_instance_type?: string
  recommended_instance_type?: string
  current_monthly_cost?: number
  recommended_monthly_cost?: number
  estimated_monthly_savings?: number
  avg_cpu_utilization?: number
  reason?: string
}

export interface AuditLog {
  id: string
  action: string
  user_email?: string
  resource_type?: string
  resource_id?: string
  resource_name?: string
  success: string
  error_message?: string
  ip_address?: string
  created_at: string
}

export interface Credential {
  id: string
  name: string
  provider: Provider
  account_id?: string
  account_alias?: string
  is_active: boolean
  last_validated?: string
  last_sync?: string
  sync_error?: string
}

export interface User {
  id: string
  email: string
  username: string
  full_name?: string
  is_active: boolean
  is_superuser: boolean
}
