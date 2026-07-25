import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import { useRovingFocus } from '../useRovingFocus'
import styles from './DropdownMenu.module.css'

export interface MenuItem {
  key: string
  label: ReactNode
  onSelect: () => void
  disabled?: boolean
}

export interface DropdownMenuProps {
  label: ReactNode
  items: MenuItem[]
}

export function DropdownMenu({ label, items }: DropdownMenuProps) {
  const [open, setOpen] = useState(false)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const wrapperRef = useRef<HTMLDivElement>(null)
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([])
  const { activeIndex, setActiveIndex, onKeyDown } = useRovingFocus(items.length)

  // Focus follows the roving index while open. This is what makes the arrow
  // keys observable to assistive technology, not just visually.
  useEffect(() => {
    if (!open) return
    itemRefs.current[activeIndex]?.focus()
  }, [open, activeIndex])

  const close = useCallback((returnFocus: boolean) => {
    setOpen(false)
    setActiveIndex(0)
    if (returnFocus) triggerRef.current?.focus()
  }, [setActiveIndex])

  useEffect(() => {
    if (!open) return
    function onDocumentMouseDown(event: MouseEvent) {
      if (wrapperRef.current?.contains(event.target as Node) !== true) close(false)
    }
    document.addEventListener('mousedown', onDocumentMouseDown)
    return () => document.removeEventListener('mousedown', onDocumentMouseDown)
  }, [open, close])

  return (
    <div className={styles.wrapper} ref={wrapperRef}>
      <Button
        ref={triggerRef}
        variant="ghost"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
      >
        {label}
      </Button>

      {open && (
        <ul
          className={styles.menu}
          role="menu"
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              event.preventDefault()
              close(true)
              return
            }
            onKeyDown(event)
          }}
        >
          {items.map((item, index) => (
            <li key={item.key} role="none">
              <button
                type="button"
                role="menuitem"
                ref={(node) => {
                  itemRefs.current[index] = node
                }}
                className={styles.item}
                disabled={item.disabled}
                // Roving tabindex: only the active item is in the tab order.
                tabIndex={index === activeIndex ? 0 : -1}
                onClick={() => {
                  if (item.disabled === true) return
                  item.onSelect()
                  close(true)
                }}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
