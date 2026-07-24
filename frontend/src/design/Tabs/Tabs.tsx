import { useEffect, useId, useRef } from 'react'
import type { ReactNode } from 'react'

import { useRovingFocus } from '../useRovingFocus'
import styles from './Tabs.module.css'

export interface TabDefinition {
  key: string
  label: ReactNode
  content: ReactNode
}

export interface TabsProps {
  /** The tablist's accessible name. */
  label: string
  tabs: TabDefinition[]
  activeKey: string
  onChange: (key: string) => void
}

export function Tabs({ label, tabs, activeKey, onChange }: TabsProps) {
  const baseId = useId()
  const activeIndexFromProps = Math.max(
    tabs.findIndex((tab) => tab.key === activeKey),
    0,
  )
  const { activeIndex, setActiveIndex, onKeyDown } = useRovingFocus(tabs.length, {
    orientation: 'horizontal',
  })
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([])
  const initialised = useRef(false)

  // Keep the roving index aligned with the controlled prop, so external changes
  // (a route change, say) do not leave the keyboard cursor somewhere else.
  useEffect(() => {
    setActiveIndex(activeIndexFromProps)
  }, [activeIndexFromProps, setActiveIndex])

  // Arrow keys select immediately (the "automatic activation" pattern), which is
  // correct for cheap, already-rendered panels. Skip the first run so mounting
  // does not fire onChange or steal focus.
  useEffect(() => {
    if (!initialised.current) {
      initialised.current = true
      return
    }
    const target = tabs[activeIndex]
    if (target !== undefined && target.key !== activeKey) {
      tabRefs.current[activeIndex]?.focus()
      onChange(target.key)
    }
  }, [activeIndex, tabs, activeKey, onChange])

  const active = tabs.find((tab) => tab.key === activeKey) ?? tabs[0]

  return (
    <div>
      <div className={styles.tablist} role="tablist" aria-label={label} onKeyDown={onKeyDown}>
        {tabs.map((tab, index) => {
          const selected = tab.key === active.key
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              id={`${baseId}-tab-${tab.key}`}
              ref={(node) => {
                tabRefs.current[index] = node
              }}
              className={[styles.tab, selected ? styles.selected : null].filter(Boolean).join(' ')}
              aria-selected={selected}
              aria-controls={`${baseId}-panel-${tab.key}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => {
                setActiveIndex(index)
                onChange(tab.key)
              }}
            >
              {tab.label}
            </button>
          )
        })}
      </div>

      <div
        className={styles.panel}
        role="tabpanel"
        id={`${baseId}-panel-${active.key}`}
        aria-labelledby={`${baseId}-tab-${active.key}`}
        tabIndex={0}
      >
        {active.content}
      </div>
    </div>
  )
}
