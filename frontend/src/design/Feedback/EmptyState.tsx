import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import styles from './feedback.module.css'

export interface EmptyStateProps {
  title: ReactNode
  description?: ReactNode
  /** An empty state with no way out is a dead end; supply an action whenever
   *  the user can actually do something about it. */
  action?: { label: string; onClick: () => void }
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className={styles.empty}>
      <h2 className={styles.emptyTitle}>{title}</h2>
      {description != null && <p className={styles.emptyDescription}>{description}</p>}
      {action !== undefined && (
        <Button variant="primary" onClick={action.onClick}>
          {action.label}
        </Button>
      )}
    </div>
  )
}
