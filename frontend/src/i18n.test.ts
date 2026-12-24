import { expect, it } from 'vitest'
import { money, setLocale, typedAmount } from './i18n'

// That both dictionaries have the same keys is checked by tsc: `ar` is typed as `typeof en`.
it('writes money exactly and reads typed amounts', () => {
  expect(money('999999999999.99')).toBe('$999,999,999,999.99')
  expect(money('-40.50', true)).toBe('-$40.50')
  expect(['10', '٢٥٫٥', '0', '1.005', '-1'].map((text) => typedAmount(text))).toEqual(['10', '25.5', undefined, undefined, undefined])
  setLocale('ar')
  expect([document.documentElement.dir, localStorage.getItem('locale')]).toEqual(['rtl', 'ar'])
})
