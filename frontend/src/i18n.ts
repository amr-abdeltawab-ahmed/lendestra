import { useSyncExternalStore } from 'react'
import { ar } from './lang/ar'
import { en } from './lang/en'

export type Locale = 'en' | 'ar'

const listeners = new Set<() => void>()
const stored = localStorage.getItem('locale')
let current: Locale = stored === 'ar' || stored === 'en' ? stored : navigator.language.startsWith('ar') ? 'ar' : 'en'

function applyToDocument() {
  document.documentElement.lang = current
  document.documentElement.dir = current === 'ar' ? 'rtl' : 'ltr'
}
applyToDocument()

export const locale = () => current

export function setLocale(next: Locale) {
  current = next
  localStorage.setItem('locale', next)
  applyToDocument()
  listeners.forEach((listener) => listener())
}

const subscribe = (listener: () => void) => {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

export function useI18n() {
  const active = useSyncExternalStore(subscribe, locale)
  return { t: active === 'ar' ? ar : en, locale: active }
}

/** Takes the decimal string as it is, so no float is involved. The same digits in both languages. */
export const money = (amount: string, signed = false) =>
  new Intl.NumberFormat('en', { style: 'currency', currency: 'USD', currencyDisplay: 'narrowSymbol', signDisplay: signed ? 'exceptZero' : 'auto' })
    .format(amount as Intl.StringNumericLiteral)

export const dateTime = (iso: string) =>
  new Intl.DateTimeFormat(current === 'ar' ? 'ar-u-nu-latn' : 'en', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso))

/** A calendar day, the same wherever it is read. */
export const day = (date: string) =>
  new Intl.DateTimeFormat(current === 'ar' ? 'ar-u-nu-latn' : 'en', { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(date))

/** A typed amount as the server expects it, Arabic-Indic digits included. Undefined if it is not one. */
export function typedAmount(text: string, zero = false) {
  const plain = text.trim().replace(/[٠-٩]/g, (digit) => String(digit.charCodeAt(0) - 0x660)).replace('٫', '.')
  return /^\d{1,12}(\.\d{1,2})?$/.test(plain) && (zero || /[1-9]/.test(plain)) ? plain : undefined
}
