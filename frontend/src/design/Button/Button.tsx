import { forwardRef } from 'react'
import type { ButtonHTMLAttributes } from 'react'

import styles from './Button.module.css'

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: 'sm' | 'md'
  fullWidth?: boolean
  /** Disables the button and announces busy WITHOUT replacing the label — a
   *  button whose text vanishes mid-action loses its accessible name. */
  loading?: boolean
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'secondary', size = 'md', fullWidth = false, loading = false, className, children, ...rest },
  ref,
) {
  const classes = [
    styles.button,
    styles[variant],
    size === 'sm' ? styles.sm : null,
    fullWidth ? styles.fullWidth : null,
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <button
      ref={ref}
      // Defaulting to "button" is deliberate: the HTML default is "submit",
      // which silently submits the nearest form on any stray button.
      type={rest.type ?? 'button'}
      className={classes}
      aria-busy={loading || undefined}
      {...rest}
      disabled={rest.disabled === true || loading}
    >
      {loading && <span className={styles.spinner} aria-hidden="true" />}
      <span className={styles.label}>{children}</span>
    </button>
  )
})
