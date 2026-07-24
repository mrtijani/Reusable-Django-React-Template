import { Button } from '../Button/Button'
import styles from './Pagination.module.css'

export interface PaginationProps {
  /** 1-indexed, matching what the status text shows. */
  page: number
  pageCount: number
  onChange: (page: number) => void
}

export function Pagination({ page, pageCount, onChange }: PaginationProps) {
  // One page is not pagination; rendering the controls anyway is noise.
  if (pageCount <= 1) return null

  return (
    <nav className={styles.pagination} aria-label="Pagination">
      <Button size="sm" disabled={page <= 1} aria-label="Previous page" onClick={() => onChange(page - 1)}>
        Previous
      </Button>
      <span className={styles.status} aria-live="polite">
        Page {page} of {pageCount}
      </span>
      <Button size="sm" disabled={page >= pageCount} aria-label="Next page" onClick={() => onChange(page + 1)}>
        Next
      </Button>
    </nav>
  )
}
