import { cloneElement, useId, useState } from 'react'
import type { ReactElement } from 'react'

import styles from './Tooltip.module.css'

export interface TooltipProps {
  content: string
  children: ReactElement<{ 'aria-describedby'?: string }>
}

/**
 * Focus-triggered as well as hover-triggered — a hover-only tooltip is invisible
 * to keyboard and touch users. aria-describedby is set unconditionally so the
 * description exists whether or not the bubble is currently painted; a tooltip
 * must never be the only carrier of information.
 */
export function Tooltip({ content, children }: TooltipProps) {
  const id = useId()
  const [visible, setVisible] = useState(false)

  return (
    <span
      className={styles.wrapper}
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocusCapture={() => setVisible(true)}
      onBlurCapture={() => setVisible(false)}
    >
      {cloneElement(children, { 'aria-describedby': id })}
      {visible && (
        <span className={styles.bubble} role="tooltip" id={id}>
          {content}
        </span>
      )}
      {!visible && (
        <span className="sr-only" id={id}>
          {content}
        </span>
      )}
    </span>
  )
}
