import { Provider } from '@/types'
import { PROVIDER_LABELS } from '@/lib/utils'

const PROVIDER_BG: Record<Provider, string> = {
  aws_ec2: 'bg-orange-50 text-orange-700 border-orange-200',
  aws_lightsail: 'bg-orange-50 text-orange-700 border-orange-200',
  gcp: 'bg-blue-50 text-blue-700 border-blue-200',
  azure: 'bg-sky-50 text-sky-700 border-sky-200',
  linode: 'bg-green-50 text-green-700 border-green-200',
}

export function ProviderBadge({ provider }: { provider: Provider }) {
  return (
    <span className={`badge ${PROVIDER_BG[provider] || 'bg-gray-50 text-gray-600 border-gray-200'}`}>
      {PROVIDER_LABELS[provider] || provider}
    </span>
  )
}
