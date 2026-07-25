import { forwardRef } from 'react'
import type { InputHTMLAttributes } from 'react'

import styles from './controls.module.css'

export type InputProps = InputHTMLAttributes<HTMLInputElement>

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input({ className, ...rest }, ref) {
  return <input ref={ref} className={[styles.control, className].filter(Boolean).join(' ')} {...rest} />
})
