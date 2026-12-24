import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { once } from '../idempotency'
import { api } from './client'

/** Money is a decimal string from the server. The browser never does arithmetic on it. */
export interface Wallet {
  balance: string
  deposit_limit: string
  daily_deposit_limit: string
  deposited_today: string
}
export interface Row {
  id: number
  kind: 'deposit' | 'withdrawal' | 'commitment' | 'refund' | 'disbursement' | 'origination_fee' | 'repayment' | 'servicing_fee'
  created_at: string
  amount: string
  balance: string
}
export interface Page<T> {
  count: number
  results: T[]
}
export type Move = 'deposits' | 'withdrawals'

export const useWallet = () => useQuery({ queryKey: ['wallet'], queryFn: () => api<Wallet>('/wallet') })

export const useStatement = (query: string) =>
  useQuery({ queryKey: ['statement', query], queryFn: () => api<Page<Row>>(`/wallet/statement${query}`), placeholderData: keepPreviousData })

export const move = (kind: Move, amount: string) => once<{ entry: number; balance: string }>(`/wallet/${kind}`, { amount })
