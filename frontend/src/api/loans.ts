import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { once } from '../idempotency'
import { api } from './client'
import type { Page } from './wallet'

export type LoanStatus = 'open' | 'active' | 'cancelled' | 'expired' | 'repaid' | 'defaulted'
export interface Reason {
  code: string
  points: number
}
export interface Loan {
  id: number
  amount: string
  raised: string
  remaining: string
  term_months: number
  apr: string
  grade: string
  purpose: string
  status: LoanStatus
  lenders: number
  funding_deadline: string
}
export interface LoanDetail extends Loan {
  mine: boolean
  committed: string
  automatic: boolean
  shares: string[]
  score_reasons: Reason[]
  origination_fee: string
  monthly_payment: string
  repaid: string
  payable: string
  overdue: string
}
export interface Instalment {
  number: number
  due_date: string
  principal: string
  interest: string
  payment: string
  balance: string
  late_fee: string
  paid: string
  state: 'upcoming' | 'due' | 'late' | 'paid'
}
export interface Payoff {
  date: string
  fees: string
  interest: string
  principal: string
  amount: string
}
export interface Quote {
  grade: string
  apr: string
  origination_fee: string
  received: string
  monthly_payment: string
  total_interest: string
  total_repaid: string
  schedule: Instalment[]
}
export interface Terms {
  amount: string
  term_months: string
}

export interface Rule {
  id: number
  grades: string[]
  max_term: number | string
  amount_per_loan: string
  max_exposure: string
  cash_reserve: string
  active: boolean
}

export interface Figures {
  invested: string
  waiting: string
  returned: string
  earned: string
  servicing_fees: string
  net_earned: string
  defaulted: string
}
export interface Share {
  loan: number
  purpose: string
  grade: string
  apr: string
  status: LoanStatus
  amount: string
  principal_repaid: string
  next_due: string | null
  automatic: boolean
}
export interface Portfolio extends Page<Share> {
  totals: Figures
  grades: (Figures & { grade: string })[]
}

export const usePortfolio = (query: string) =>
  useQuery({ queryKey: ['portfolio', query], queryFn: () => api<Portfolio>(`/portfolio${query}`), placeholderData: keepPreviousData })
// No placeholder from the page before: rules are numbered by their place, and are acted on by it.
export const useRules = (query: string) => useQuery({ queryKey: ['rules', query], queryFn: () => api<Page<Rule>>(`/auto-invest${query}`) })
export const saveRule = ({ id, ...body }: Omit<Rule, 'id'> & { id?: number }) =>
  api<Rule>(id ? `/auto-invest/${id}` : '/auto-invest', { method: id ? 'PUT' : 'POST', body })
export const removeRule = (id: number) => api(`/auto-invest/${id}`, { method: 'DELETE' })
export const useMarket = (query: string) =>
  useQuery({ queryKey: ['market', query], queryFn: () => api<Page<Loan>>(`/marketplace${query}`), placeholderData: keepPreviousData })
export const useLoan = (id: string) => useQuery({ queryKey: ['loan', id], queryFn: () => api<LoanDetail>(`/loans/${id}`) })
export const useSchedule = (id: string) => useQuery({ queryKey: ['schedule', id], queryFn: () => api<Instalment[]>(`/loans/${id}/schedule`) })
export const quote = (terms: Terms) => api<Quote>(`/loans/quote?${new URLSearchParams({ ...terms })}`)
export const apply = (body: Terms & { purpose: string }) => api<{ loan: number }>('/loans', { method: 'POST', body })
export const commit = (id: number, amount: string) => once<{ status: LoanStatus }>(`/loans/${id}/commitments`, { amount })
export const cancel = (id: number) => once(`/loans/${id}/cancel`, {})
export const usePayoff = (id: number) => useQuery({ queryKey: ['payoff', id], queryFn: () => api<Payoff>(`/loans/${id}/payoff`) })
export const pay = (id: number, amount: string) => once<{ status: LoanStatus }>(`/loans/${id}/payments`, { amount })
export const payOff = (id: number, amount: string) => once<{ status: LoanStatus }>(`/loans/${id}/payoff`, { amount })
