// What the worker in Python is there for, done as people do it: through the page and the server.

import { expect, test } from '@playwright/test'

// Where it is the second of March already, and still the first in most other places. The browser speaks German, the
// page does not.
test.use({ timezoneId: 'Pacific/Auckland', locale: 'de-DE' })

test('somebody says a day in their own words and learns which one it is', async ({ page }) => {
  await page.clock.setFixedTime('2026-03-01T20:00:00Z')
  await page.goto('/')
  const find = async (words: string) => {
    await page.getByLabel('Day in words').fill(words)
    await page.getByRole('button', { name: 'Find day' }).click()
  }

  await find('vor drei Tagen')
  await expect(page.getByRole('status')).toHaveText('“vor drei Tagen” is Friday, February 27, 2026.')

  await find('banana')
  await expect(page.getByRole('status')).toHaveText('Nobody can tell which day “banana” is.')

  // Nothing is asked, and the words are still there.
  await find('  ')
  await expect(page.locator('input[name=words]:invalid')).toHaveValue('  ')
})
