import { useEffect, useRef } from 'react'
import type { RefObject } from 'react'

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',')

/**
 * Keeps Tab inside `container` while `active`, focuses the first focusable
 * element on activation, and restores focus to whatever was focused before.
 *
 * Restoring focus is the part people forget: a dialog that closes and dumps
 * focus onto <body> strands keyboard and screen-reader users at the top of the
 * document with no idea where they were.
 *
 * Zero-focusable fallback: if the container has no focusable descendants, focus
 * moves to the container itself — for that to work the consumer MUST set
 * `tabIndex={-1}` on the element it hands back via the returned ref.
 */
export function useFocusTrap(active: boolean): RefObject<HTMLElement | null> {
  const containerRef = useRef<HTMLElement | null>(null)
  const previouslyFocused = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!active) return

    previouslyFocused.current = document.activeElement as HTMLElement | null

    const container = containerRef.current
    if (container === null) return

    const focusables = () => Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE))

    const first = focusables()[0]
    // Fall back to the container itself so focus is never left outside.
    if (first !== undefined) first.focus()
    else container.focus()

    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== 'Tab') return
      const items = focusables()
      if (items.length === 0) {
        event.preventDefault()
        return
      }
      const firstItem = items[0]
      const lastItem = items[items.length - 1]

      if (event.shiftKey && document.activeElement === firstItem) {
        event.preventDefault()
        lastItem.focus()
      } else if (!event.shiftKey && document.activeElement === lastItem) {
        event.preventDefault()
        firstItem.focus()
      }
    }

    document.addEventListener('keydown', onKeyDown, true)
    return () => {
      document.removeEventListener('keydown', onKeyDown, true)
      previouslyFocused.current?.focus()
    }
  }, [active])

  return containerRef
}
