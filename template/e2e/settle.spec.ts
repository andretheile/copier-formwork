// What people come for, done as they do it: through the page, with what they see and press.

import { expect, test } from '@playwright/test'

test('friends write down what they paid and see who pays whom', async ({ page }) => {
  const problems: string[] = []
  page.on('pageerror', (error) => problems.push(error.message))
  page.on('console', (message) => message.type() === 'error' && problems.push(message.text()))

  const add = async (payer: string, amount: string, sharedBy: string) => {
    await page.getByLabel('Paid by').fill(payer)
    await page.getByLabel('Amount').fill(amount)
    await page.getByLabel('Shared by').fill(sharedBy)
    await page.getByRole('button', { name: 'Add expense' }).click()
  }
  const toBeEven = page.getByRole('list', { name: 'To be even' }).getByRole('listitem')

  await page.goto('/')
  await add('Ada', '30', 'Ada, Ben, Cy')
  await expect(toBeEven).toHaveText(['Ben pays Ada 10.00', 'Cy pays Ada 10.00'])

  await add('Ben', '10.01', 'Ada, Ben')
  await expect(toBeEven).toHaveText(['Cy pays Ada 10.00', 'Ben pays Ada 4.99'])
  await expect(page.getByRole('list', { name: 'Paid' }).getByRole('listitem')).toHaveCount(2)

  expect(problems).toEqual([])
})

test('nothing is cut off on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 })
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375)
})
