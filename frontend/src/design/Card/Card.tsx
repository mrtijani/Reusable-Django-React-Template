import type { HTMLAttributes, ReactNode } from 'react'

import styles from './Card.module.css'

export interface CardProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  title?: ReactNode
  /** Rendered at the right of the header — usually a Button. */
  actions?: ReactNode
  /** When there is no header, pad the body directly. Default true. */
  padded?: boolean
}

export function Card({ title, actions, padded = true, className, children, ...rest }: CardProps) {
  const hasHeader = title != null || actions != null
  const classes = [styles.card, !hasHeader && padded ? styles.padded : null, className].filter(Boolean).join(' ')

  return (
    <div className={classes} {...rest}>
      {hasHeader && (
        <div className={styles.header}>
          {title != null && <h2 className={styles.title}>{title}</h2>}
          {actions != null && <div>{actions}</div>}
        </div>
      )}
      {hasHeader ? <div className={styles.body}>{children}</div> : children}
    </div>
  )
}
