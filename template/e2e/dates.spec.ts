// What another program gets over HTTP: the day that somebody meant.

import { expect, test } from '@playwright/test'

test('a client learns which day somebody meant', async ({ request }) => {
  const question = { words: 'vor drei Tagen', today: '2026-03-02' }
  const answer = await request.post('/api/day', { data: question })
  expect(await answer.json()).toEqual({ day: '2026-02-27' })
})
