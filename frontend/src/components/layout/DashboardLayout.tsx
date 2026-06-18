'use client'

import { Sidebar } from './Sidebar'
import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useAuthStore } from '@/lib/store'
import { authApi } from '@/lib/api'

export function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { setUser, isAuthenticated } = useAuthStore()
  const router = useRouter()

  useEffect(() => {
    const token = localStorage.getItem('access_token')
    if (!token) {
      router.push('/login')
      return
    }
    if (!isAuthenticated) {
      authApi.me().then((r) => setUser(r.data)).catch(() => router.push('/login'))
    }
  }, [])

  return (
    <div className="flex min-h-screen bg-gray-50">
      <Sidebar />
      <main className="flex-1 flex flex-col overflow-hidden">
        {children}
      </main>
    </div>
  )
}
