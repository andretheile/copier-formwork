// The only file that knows the API: its addresses, its field names, and how it says no.

export type Expense = { payer: string; cents: number; sharedBy: string[] }
export type Payment = { from: string; to: string; cents: number }

/** The payments after which everybody has paid their share. */
export async function settle(expenses: Expense[]): Promise<Payment[]> {
  const answer = await fetch('/api/settle', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(expenses.map(({ payer, cents, sharedBy }) => ({ payer, cents, shared_by: sharedBy }))),
  })
  if (!answer.ok) throw new Error(await answer.text())
  return answer.json()
}
