import { forwardRef } from 'react'
import type { InputHTMLAttributes, ReactNode } from 'react'

import styles from './controls.module.css'

export interface ChoiceProps extends InputHTMLAttributes<HTMLInputElement> {
  label: ReactNode
}

/** Owns its own label: the control sits inline with its text, so wrapping is
 *  both the correct association and the correct click target. */
export const Checkbox = forwardRef<HTMLInputElement, ChoiceProps>(function Checkbox(
  { label, className, ...rest },
  ref,
) {
  return (
    <label className={[styles.choice, className].filter(Boolean).join(' ')}>
      <input ref={ref} type="checkbox" className={styles.choiceInput} {...rest} />
      <span>{label}</span>
    </label>
  )
})
