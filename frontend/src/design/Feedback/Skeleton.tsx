import styles from './feedback.module.css'

/**
 * A shape-of-the-content placeholder, not a spinner. Hidden from assistive
 * technology entirely — a screen reader user gains nothing from four grey bars;
 * the surrounding region carries the busy state instead.
 */
export function Skeleton({ lines = 3, width = '100%' }: { lines?: number; width?: string }) {
  return (
    <div className={styles.skeleton} aria-hidden="true" style={{ width }}>
      {Array.from({ length: lines }, (_, index) => (
        <div key={index} className={styles.line} data-skeleton-line="" />
      ))}
    </div>
  )
}
