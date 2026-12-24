import { expect, test, type Browser, type Page } from '@playwright/test'

const staff = { email: process.env.E2E_STAFF_EMAIL ?? '', password: process.env.E2E_STAFF_PASSWORD ?? '' }

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
const row = (page: Page, kind: string, amount: string) => page.getByRole('listitem').filter({ hasText: kind }).filter({ hasText: amount })

/** A person in a browser of their own, so that nobody signs in twice (sign-ins are throttled). */
const visitor = async (browser: Browser) => (await browser.newContext()).newPage()

async function register(page: Page, role: 'Borrow' | 'Lend', email: string) {
  await page.goto('/register')
  await page.getByRole('radio', { name: new RegExp(`^${role}`) }).check()
  await page.getByLabel('Full name').fill(`Flow ${role}`)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill('flow-password-1')
  await button(page, 'Create account').click()
  await page.getByRole('link', { name: 'Identity check' }).click()
  await page.getByLabel('Legal name').fill(`Flow ${role}`)
  await page.getByLabel('Date of birth').fill('1990-05-01')
  await page.getByLabel('Country').fill('Egypt')
  await button(page, 'Send for review').click()
  await expect(page.getByRole('heading', { name: 'Being checked' })).toBeVisible()
}

async function deposit(page: Page, amount: string) {
  await page.goto('/wallet')
  await button(page, 'Deposit').click()
  await page.getByLabel('Amount').fill(amount)
  await button(page, 'Continue').click()
  await button(page, 'Confirm').click()
  await expect(page.getByText('Deposit recorded')).toBeVisible()
}

async function fitsInArabic(page: Page, heading: string | RegExp) {
  await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0)
}

test('register, approve, fund, repay, and read it in Arabic on a phone', async ({ browser }) => {
  expect(staff.email && staff.password, 'set E2E_STAFF_EMAIL and E2E_STAFF_PASSWORD').toBeTruthy()
  const run = Date.now()
  const emails = [`flow-lender-${run}@example.com`, `flow-borrower-${run}@example.com`]
  const purpose = `Flow oven ${run}`
  const [lender, borrower, admin] = [await visitor(browser), await visitor(browser), await visitor(browser)]
  await register(lender, 'Lend', emails[0])
  await register(borrower, 'Borrow', emails[1])

  await admin.goto('/signin')
  await admin.getByLabel('Email').fill(staff.email)
  await admin.getByLabel('Password', { exact: true }).fill(staff.password)
  await button(admin, 'Sign in').click()
  await admin.getByRole('navigation').getByRole('link', { name: 'ID checks' }).click()
  for (const email of emails) {
    const card = admin.getByRole('listitem').filter({ hasText: email })
    await card.getByRole('button', { name: 'Approve' }).click()
    await expect(card).toHaveCount(0)
  }
  await deposit(lender, '1500')

  // Grade A, 8% a year. 36 months is past the longest term of the demo data's auto-invest rule.
  await borrower.goto('/apply')
  await borrower.getByLabel('Monthly income').fill('9000')
  await borrower.getByLabel('Monthly debt payments').fill('600')
  await borrower.getByLabel('Months in your job').fill('72')
  await button(borrower, 'See my grade').click()
  await borrower.getByLabel('Amount').fill('1200')
  await borrower.getByLabel('Term in months').fill('36')
  await borrower.getByLabel('What is it for?').fill(purpose)
  await button(borrower, 'Preview payments').click()
  await button(borrower, 'List the loan').click()
  await button(borrower, 'Confirm').click()
  await borrower.waitForURL(/\/loans\/\d+$/)
  const loan = new URL(borrower.url()).pathname

  // The market and the loan page in Arabic, dark, at phone width, while the listing is there to see.
  const desktop = lender.viewportSize()!
  await lender.setViewportSize({ width: 360, height: 780 })
  await lender.emulateMedia({ colorScheme: 'dark' })
  await lender.goto('/market?term_months=36')
  await button(lender, 'العربية').click()
  await fitsInArabic(lender, 'السوق')
  await lender.reload()
  await fitsInArabic(lender, 'السوق')
  await lender.getByRole('link', { name: purpose }).click()
  await expect(lender.getByText(purpose)).toBeVisible()
  await fitsInArabic(lender, /^القرض/)
  expect(await lender.evaluate(() => document.cookie)).toMatch(/^lendestra_csrf=[^;]+$/)
  await button(lender, 'English').click()
  await lender.setViewportSize(desktop)

  await lender.getByRole('link', { name: 'Fund this loan' }).click()
  await button(lender, 'All that is left').click()
  await button(lender, 'Continue').click()
  await button(lender, 'Confirm').click()
  await expect(lender.getByText('Being repaid')).toBeVisible()

  // On the borrower's home a running loan shows its amount, not its funding.
  await borrower.goto('/dashboard')
  const card = borrower.getByRole('link', { name: purpose })
  await expect(card).toContainText('$1,200.00')
  await expect(card.getByRole('img', { name: 'Funding' })).toHaveCount(0)

  // 36 instalments of $37.60; the first has $8.00 interest. Paying off the same day adds none.
  await deposit(borrower, '100')
  await borrower.goto(`${loan}/repay`)
  await button(borrower, 'All you can pay now').click()
  await expect(borrower.getByLabel('Amount')).toHaveValue('37.60')
  await button(borrower, 'Continue').click()
  await button(borrower, 'Confirm').click()
  await expect(borrower.getByText('$29.60 of $1,200.00 repaid')).toBeVisible()
  await borrower.goto(`${loan}/repay`)
  await button(borrower, 'Pay it off').click()
  await expect(borrower.getByRole('dialog')).toContainText('$1,170.40')
  await button(borrower, 'Confirm').click()
  await expect(borrower.getByText('Repaid', { exact: true })).toBeVisible()

  await borrower.goto('/wallet/statement')
  for (const [kind, amount] of [['Loan paid out', '+$1,200.00'], ['Origination fee', '-$36.00'], ['Repayment', '-$37.60'], ['Repayment', '-$1,170.40']])
    await expect(row(borrower, kind, amount)).toHaveCount(1)
  await lender.goto('/wallet/statement')
  for (const [kind, amount] of [['Loan share', '-$1,200.00'], ['Repayment', '+$37.60'], ['Repayment', '+$1,170.40'], ['Servicing fee', '-$11.70']])
    await expect(row(lender, kind, amount)).toHaveCount(1)
  // $1,500 - $1,200 + $1,208.00 repaid - $12.08 of servicing fees.
  await expect(lender.getByText('$1,495.92')).toBeVisible()
})
