import type { ReactNode } from 'react'

import styles from './Field.module.css'

export interface FieldControlProps {
  id: string
  'aria-describedby': string | undefined
  'aria-invalid': true | undefined
  required: boolean | undefined
}

export interface FieldProps {
  id: string
  label: ReactNode
  hint?: ReactNode
  error?: ReactNode
  required?: boolean
  /** A render prop rather than cloneElement: the control receives its wiring as
   *  real, type-checked props instead of props injected behind its back. */
  children: (props: FieldControlProps) => ReactNode
}

export function Field({ id, label, hint, error, required, children }: FieldProps) {
  const hintId = hint == null ? null : `${id}-hint`
  const errorId = error == null ? null : `${id}-error`
  const describedBy = [hintId, errorId].filter(Boolean).join(' ')

  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={id}>
        {label}
        {/* The asterisk is CSS-generated content, not a text node: `getByLabelText`
            matches on the label element's raw textContent, and a literal "*" text
            node would corrupt that match (e.g. "Email" no longer equals "Email*").
            aria-hidden keeps it out of the accessible name too, so screen readers
            rely on `required` on the control itself, not decorative punctuation. */}
        {required === true && <span className={styles.required} aria-hidden="true" />}
      </label>

      {children({
        id,
        'aria-describedby': describedBy === '' ? undefined : describedBy,
        'aria-invalid': error == null ? undefined : true,
        required,
      })}

      {hint != null && (
        <span className={styles.hint} id={hintId ?? undefined}>
          {hint}
        </span>
      )}
      {error != null && (
        <span className={styles.error} id={errorId ?? undefined} role="alert">
          {error}
        </span>
      )}
    </div>
  )
}
