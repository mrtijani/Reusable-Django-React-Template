import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import styles from './Alert.module.css'

export type AlertTone = 'info' | 'success' | 'warning' | 'danger'

export interface AlertProps {
  id?: string
  'data-testid'?: string
  tone?: AlertTone
  title?: ReactNode
  children: ReactNode
  /** When supplied, renders the standard "Try again" affordance. An error that
   *  cannot be retried must not pretend it can. */
  onRetry?: () => void
}

export function Alert({ id, 'data-testid': testId, tone = 'info', title, children, onRetry }: AlertProps) {
  return (
    <div
      id={id}
      data-testid={testId}
      className={[styles.alert, styles[tone]].join(' ')}
      // A danger alert interrupts; everything else is polite. Using role=alert
      // for success makes screen readers shout about routine outcomes.
      role={tone === 'danger' ? 'alert' : 'status'}
    >
      {title != null && <span className={styles.title}>{title}</span>}
      <span>{children}</span>
      {onRetry !== undefined && (
        <span className={styles.actions}>
          <Button size="sm" onClick={onRetry}>
            Try again
          </Button>
        </span>
      )}
    </div>
  )
}
