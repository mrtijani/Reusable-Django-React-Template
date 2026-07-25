import { useCallback, useState } from 'react'
import type { KeyboardEvent } from 'react'

export interface RovingFocusOptions {
  orientation?: 'vertical' | 'horizontal'
  loop?: boolean
}

/**
 * The roving-tabindex pattern: exactly one item in the set is tabbable at a
 * time, and the arrow keys move which one. Shared by DropdownMenu and Tabs so
 * the two cannot drift into different keyboard behaviour.
 */
export function useRovingFocus(itemCount: number, options: RovingFocusOptions = {}) {
  const { orientation = 'vertical', loop = true } = options
  const [activeIndex, setActiveIndex] = useState(0)

  const next = orientation === 'vertical' ? 'ArrowDown' : 'ArrowRight'
  const previous = orientation === 'vertical' ? 'ArrowUp' : 'ArrowLeft'

  const onKeyDown = useCallback(
    (event: KeyboardEvent<HTMLElement>) => {
      if (itemCount === 0) return

      const move = (delta: number) => {
        event.preventDefault()
        setActiveIndex((current) => {
          const raw = current + delta
          if (loop) return (raw + itemCount) % itemCount
          return Math.min(Math.max(raw, 0), itemCount - 1)
        })
      }

      if (event.key === next) move(1)
      else if (event.key === previous) move(-1)
      else if (event.key === 'Home') {
        event.preventDefault()
        setActiveIndex(0)
      } else if (event.key === 'End') {
        event.preventDefault()
        setActiveIndex(itemCount - 1)
      }
    },
    [itemCount, next, previous, loop],
  )

  return { activeIndex, setActiveIndex, onKeyDown }
}
