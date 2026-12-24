import { useQuery } from '@tanstack/react-query'
import { api } from './client'
import type { Loan, Reason } from './loans'
import type { Page } from './wallet'

export interface Verification {
  status: 'none' | 'pending' | 'approved' | 'rejected'
  reason: string
  legal_name: string
  date_of_birth: string | null
  country: string
}
export interface Credit {
  declared: boolean
  monthly_income: string | null
  monthly_debt: string | null
  employment_months: number | null
  score: number
  grade: string
  apr: string
  max_amount: string
  reasons: Reason[]
}

export const useVerification = () => useQuery({ queryKey: ['verification'], queryFn: () => api<Verification>('/me/verification') })
export const submitVerification = (body: object) => api<Verification>('/me/verification', { method: 'POST', body })
export const useCredit = () => useQuery({ queryKey: ['credit'], queryFn: () => api<Credit>('/me/credit') })
export const declare = (body: object) => api<Credit>('/me/credit', { method: 'PUT', body })
export const useMyLoans = (query: string) => useQuery({ queryKey: ['my-loans', query], queryFn: () => api<Page<Loan>>(`/me/loans${query}`) })
