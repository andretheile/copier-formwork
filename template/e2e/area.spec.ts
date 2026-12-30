// What another program gets over HTTP: the ground that outlines cover together.

import { expect, test } from '@playwright/test'

test('a client learns what two sheets cover', async ({ request }) => {
  const sheet = [[0, 0], [2, 0], [2, 1], [0, 1]]
  const halfOverIt = [[1, 0], [3, 0], [3, 1], [1, 1]]
  const answer = await request.post('/api/covered', { data: { outlines: [sheet, halfOverIt] } })
  expect(await answer.json()).toEqual({ area: 3 })
})
