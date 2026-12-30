import { type SubmitEvent, useState } from 'react'

import { type Expense, type Payment, settle } from './api'

const money = (cents: number) => (cents / 100).toFixed(2)

export function App() {
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [payments, setPayments] = useState<Payment[]>([])
  const [problem, setProblem] = useState('')

  async function add(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const field = (name: string) => String(new FormData(form).get(name)).trim()
    const sharedBy = field('sharedBy').split(',').map((person) => person.trim()).filter(Boolean)
    const all = [...expenses, { payer: field('payer'), cents: Math.round(Number(field('amount')) * 100), sharedBy }]
    try {
      setPayments(await settle(all))
      setExpenses(all)
      setProblem('')
      form.reset()
    } catch (error) {
      setProblem(`That was not added. ${error instanceof Error ? error.message : error}`)
    }
  }

  return (
    <main>
      <h1>Settle up</h1>
      <form onSubmit={add}>
        <label>
          Paid by <input name="payer" required />
        </label>
        <label>
          Amount <input name="amount" type="number" min="0.01" step="0.01" required />
        </label>
        <label>
          Shared by <input name="sharedBy" placeholder="Ada, Ben" required />
        </label>
        <button>Add expense</button>
      </form>
      <p role="alert">{problem}</p>
      {expenses.length > 0 && (
        <>
          <h2 id="paid">Paid</h2>
          <ul aria-labelledby="paid">
            {expenses.map(({ payer, cents, sharedBy }, nth) => (
              <li key={nth}>
                {payer} paid {money(cents)} for {sharedBy.join(', ')}
              </li>
            ))}
          </ul>
          <h2 id="even">To be even</h2>
          <ul aria-labelledby="even">
            {payments.map(({ from, to, cents }) => (
              <li key={`${from} ${to}`}>
                {from} pays {to} {money(cents)}
              </li>
            ))}
          </ul>
        </>
      )}
    </main>
  )
}
