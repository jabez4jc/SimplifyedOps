import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
import { ServerStatus, Provider } from '@/types'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatCurrency(amount: number, currency = 'USD'): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount)
}

export function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString)
  const now = new Date()
  const diff = now.getTime() - date.getTime()
  const minutes = Math.floor(diff / 60000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  return `${days}d ago`
}

export const STATUS_COLORS: Record<ServerStatus, string> = {
  running: 'bg-green-100 text-green-800 border-green-200',
  stopped: 'bg-gray-100 text-gray-700 border-gray-200',
  pending: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  stopping: 'bg-orange-100 text-orange-800 border-orange-200',
  starting: 'bg-blue-100 text-blue-800 border-blue-200',
  rebooting: 'bg-purple-100 text-purple-800 border-purple-200',
  terminated: 'bg-red-100 text-red-800 border-red-200',
  unknown: 'bg-gray-100 text-gray-500 border-gray-200',
}

export const STATUS_DOT: Record<ServerStatus, string> = {
  running: 'bg-green-500',
  stopped: 'bg-gray-400',
  pending: 'bg-yellow-400',
  stopping: 'bg-orange-400',
  starting: 'bg-blue-400',
  rebooting: 'bg-purple-400',
  terminated: 'bg-red-500',
  unknown: 'bg-gray-300',
}

export const PROVIDER_LABELS: Record<Provider, string> = {
  aws_ec2: 'AWS EC2',
  aws_lightsail: 'Lightsail',
  gcp: 'GCP',
  azure: 'Azure',
  linode: 'Linode',
}

export const PROVIDER_COLORS: Record<Provider, string> = {
  aws_ec2: '#FF9900',
  aws_lightsail: '#FF9900',
  gcp: '#4285F4',
  azure: '#0078D4',
  linode: '#02B159',
}
