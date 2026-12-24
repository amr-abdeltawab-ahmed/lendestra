import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from './client'
import type { LoanStatus } from './loans'
import type { Verification } from './me'
import type { Page, Row } from './wallet'

export interface Review extends Verification {
  id: number
  email: string
  role: 'borrower' | 'lender'
}

export const useVerifications = (query: string) =>
  useQuery({ queryKey: ['verifications', query], queryFn: () => api<Page<Review>>(`/admin/verifications${query}`), placeholderData: keepPreviousData })
export const decide = (id: number, decision: 'approved' | 'rejected', reason = '') =>
  api<Review>(`/admin/verifications/${id}/decision`, { method: 'POST', body: { decision, reason } })

export interface Report {
  statuses: Record<LoanStatus, number>
  paid_out: number
  volume: string
  listings_ended: number
  funding_rate: string | null
  principal_owed: string
  principal_late: string
  delinquency_rate: string | null
  origination_fees: string
  servicing_fees: string
  fee_income: string
  problems: string[]
}
export interface AdminLoan {
  id: number
  borrower: string
  grade: string
  apr: string
  amount: string
  raised: string
  status: LoanStatus
  next_due: string | null
  days_late: number
}

export const useReports = () => useQuery({ queryKey: ['reports'], queryFn: () => api<Report>('/admin/reports') })
export const useAdminLoans = (query: string) =>
  useQuery({ queryKey: ['adminLoans', query], queryFn: () => api<Page<AdminLoan>>(`/admin/loans${query}`), placeholderData: keepPreviousData })

export interface Entry {
  id: number
  created_at: string
  kind: Row['kind']
  loan: number | null
  postings: { account: 'user_cash' | 'escrow' | 'fees' | 'external'; user: number | null; name: string | null; amount: string }[]
}
export const useEntries = (query: string) =>
  useQuery({ queryKey: ['entries', query], queryFn: () => api<Page<Entry>>(`/admin/ledger/entries${query}`), placeholderData: keepPreviousData })
