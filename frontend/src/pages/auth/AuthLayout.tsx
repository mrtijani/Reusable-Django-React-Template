import type { ReactNode } from 'react'

import { Card } from '../../design'
import styles from './AuthLayout.module.css'

/**
 * The frame the five unauthenticated screens share. Kept local to pages/auth
 * rather than promoted into design/: it encodes a product decision (one centred
 * column, brandless) rather than a reusable primitive.
 */
export function AuthLayout({
  title,
  children,
  footer,
}: {
  title: string
  children: ReactNode
  footer?: ReactNode
}) {
  return (
    <main className={styles.page}>
      <div className={styles.panel}>
        <h1 className={styles.title}>{title}</h1>
        <Card>{children}</Card>
        {footer != null && <div className={styles.footer}>{footer}</div>}
      </div>
    </main>
  )
}
