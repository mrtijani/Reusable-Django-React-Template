import { forwardRef } from 'react'

import type { ChoiceProps } from './Checkbox'
import styles from './controls.module.css'

export const Radio = forwardRef<HTMLInputElement, ChoiceProps>(function Radio({ label, className, ...rest }, ref) {
  return (
    <label className={[styles.choice, className].filter(Boolean).join(' ')}>
      <input ref={ref} type="radio" className={styles.choiceInput} {...rest} />
      <span>{label}</span>
    </label>
  )
})
