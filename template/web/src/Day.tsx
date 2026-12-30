// What the worker in Python can do, for whoever is at the page. It asks the server like everything else here does.

import { useActionState } from 'react'

import { dayMeant } from './api'

// In the language of the page, whatever the browser speaks.
const inWords = (day: string) => new Date(`${day}T00:00`).toLocaleDateString('en', { dateStyle: 'full' })

export function Day() {
  const [{ words, answer }, ask, asking] = useActionState(
    async (_: unknown, form: FormData) => {
      const words = String(form.get('words')).trim()
      try {
        const day = await dayMeant(words)
        return { words, answer: day ? `“${words}” is ${inWords(day)}.` : `Nobody can tell which day “${words}” is.` }
      } catch (error) {
        return { words, answer: error instanceof Error ? error.message : String(error) }
      }
    },
    { words: '', answer: '' },
  )

  return (
    <section>
      <h2>Which day was it?</h2>
      <form action={ask}>
        <label>
          Day in words{' '}
          {/* React empties the form afterwards. The words stay, for whoever has to try again. */}
          <input name="words" defaultValue={words} placeholder="vor drei Tagen" maxLength={100} required pattern=".*\S.*" title="A day, not only spaces" />
        </label>
        <button disabled={asking}>Find day</button>
      </form>
      {/* A worker that hangs takes five seconds to give up. */}
      <p role="status">{asking ? 'One moment…' : answer}</p>
    </section>
  )
}
