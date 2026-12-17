import { useEffect, useId, useState } from 'react'
import { geocode } from '../api'

export default function LocationInput({ label, value, onChange, placeholder }) {
  const id = useId()
  const [text, setText] = useState(value?.label || '')
  const [options, setOptions] = useState([])
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (value) setText(value.label)
  }, [value])

  useEffect(() => {
    if (!open || text.trim().length < 2 || text === value?.label) {
      setOptions([])
      return undefined
    }
    let cancelled = false
    const timer = setTimeout(async () => {
      setBusy(true)
      try {
        const found = await geocode(text)
        if (!cancelled) setOptions(Array.isArray(found) ? found : [])
      } catch {
        if (!cancelled) setOptions([])
      } finally {
        if (!cancelled) setBusy(false)
      }
    }, 300)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [text, open, value])

  const pick = (opt) => {
    onChange(opt)
    setText(opt.label)
    setOpen(false)
  }

  return (
    <div className="field loc">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder={placeholder}
        autoComplete="off"
        onChange={(e) => {
          setText(e.target.value)
          setOpen(true)
          if (value) onChange(null)
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
      />
      {open && (options.length > 0 || busy) && (
        <ul className="suggest" role="listbox">
          {busy && options.length === 0 && <li className="muted">Searching…</li>}
          {options.map((o) => (
            <li key={`${o.lat},${o.lon}`} role="option" aria-selected="false" onMouseDown={() => pick(o)}>
              {o.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
