import { cn, STATUS_COLORS, STATUS_DOT } from '@/lib/utils'
import { ServerStatus } from '@/types'

interface Props {
  status: ServerStatus
  size?: 'sm' | 'md'
}

export function StatusBadge({ status, size = 'md' }: Props) {
  return (
    <span className={cn('badge', STATUS_COLORS[status], size === 'sm' && 'text-xs py-0')}>
      <span className={cn('w-1.5 h-1.5 rounded-full', STATUS_DOT[status])} />
      {status}
    </span>
  )
}
