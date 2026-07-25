import styles from './feedback.module.css'

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return <span className={styles.spinner} role="status" aria-label={label} />
}
