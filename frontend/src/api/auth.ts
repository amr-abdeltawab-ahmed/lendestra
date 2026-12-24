import { useQuery } from '@tanstack/react-query'
import { api } from './client'

export type Role = 'borrower' | 'lender' | 'staff'
export interface User {
  id: number
  email: string
  name: string
  role: Role
  identity_status: 'none' | 'pending' | 'approved' | 'rejected'
}
export interface Registration {
  email: string
  name: string
  password: string
  role: 'borrower' | 'lender'
}

type Session = { user: User | null }

export const useUser = () => useQuery({ queryKey: ['session'], queryFn: () => api<Session>('/auth/session').then((s) => s.user) })

export const signIn = (body: { email: string; password: string }) => api<Session>('/auth/login', { method: 'POST', body }).then((s) => s.user!)
export const register = (body: Registration) => api<Session>('/auth/register', { method: 'POST', body }).then((s) => s.user!)
export const signOut = () => api('/auth/logout', { method: 'POST' })
export const changePassword = (body: { old_password: string; new_password: string }) => api('/auth/password', { method: 'POST', body })
