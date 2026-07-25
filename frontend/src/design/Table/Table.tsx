import type { ReactNode } from 'react'

import styles from './Table.module.css'

export interface Column<Row> {
  key: string
  header: string
  cell: (row: Row) => ReactNode
  align?: 'start' | 'end'
}

export interface TableProps<Row> {
  /** Required: a table with no accessible name is unnavigable. Visually hidden
   *  by default — the surrounding Card usually shows the same words. */
  caption: string
  columns: Column<Row>[]
  rows: Row[]
  rowKey: (row: Row) => string
  /** Rendered INSTEAD of the table when rows is empty — usually an EmptyState. */
  empty?: ReactNode
}

export function Table<Row>({ caption, columns, rows, rowKey, empty }: TableProps<Row>) {
  if (rows.length === 0 && empty !== undefined) {
    return <>{empty}</>
  }

  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <caption className={styles.caption}>{caption}</caption>
        <thead className={styles.head}>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={[styles.headerCell, column.align === 'end' ? styles.end : null]
                  .filter(Boolean)
                  .join(' ')}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)} className={styles.row}>
              {columns.map((column) => (
                <td
                  key={column.key}
                  // data-label drives the mobile card stack's ::before label. It
                  // is the whole reason this table never needs to scroll.
                  data-label={column.header}
                  className={[styles.cell, column.align === 'end' ? styles.end : null].filter(Boolean).join(' ')}
                >
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
