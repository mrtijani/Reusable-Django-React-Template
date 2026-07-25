import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import { useFocusTrap } from '../useFocusTrap'
import styles from './AppShell.module.css'

export interface NavItem {
  key: string
  label: string
  to: string
  current?: boolean
}

export interface AppShellProps {
  brand: ReactNode
  nav: NavItem[]
  /** Notification bell, theme toggle, user menu — supplied by the app. */
  headerActions?: ReactNode
  children: ReactNode
}

const CONTENT_ID = 'app-content'

export function AppShell({ brand, nav, headerActions, children }: AppShellProps) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  // The trap is active only while the drawer is a real overlay. Above md it is a
  // static rail and trapping focus there would be wrong. drawerOpen can only ever
  // become true via the menu button, which is display:none at md+, so drawerOpen
  // is structurally false at desktop widths — the trap can never engage on the rail.
  const drawerRef = useFocusTrap(drawerOpen)

  useEffect(() => {
    if (!drawerOpen) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') setDrawerOpen(false)
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [drawerOpen])

  // Crossing into desktop turns the drawer into a static rail; force it closed so
  // the focus trap releases and focus isn't stranded on what's now a permanent
  // sidebar. Covers window resize, device rotation, split-screen, and docking.
  // 768px mirrors the CSS `@media (min-width: 768px)` breakpoint (--bp-md) — kept
  // as a literal because matchMedia cannot read CSS custom properties.
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const query = window.matchMedia('(min-width: 768px)')
    const onChange = (event: MediaQueryListEvent) => {
      if (event.matches) setDrawerOpen(false)
    }
    query.addEventListener('change', onChange)
    return () => query.removeEventListener('change', onChange)
  }, [])

  return (
    <>
      <a className={styles.skipLink} href={`#${CONTENT_ID}`}>
        Skip to content
      </a>

      <header className={styles.header}>
        <Button
          className={styles.menuButton}
          variant="ghost"
          size="sm"
          aria-expanded={drawerOpen}
          aria-controls="app-nav"
          aria-label={drawerOpen ? 'Close navigation' : 'Open navigation'}
          onClick={() => setDrawerOpen((current) => !current)}
        >
          <span aria-hidden="true">☰</span>
        </Button>
        <span className={styles.brand}>{brand}</span>
        {headerActions != null && <div className={styles.headerActions}>{headerActions}</div>}
      </header>

      <div className={styles.layout}>
        {drawerOpen && <div className={styles.scrim} onClick={() => setDrawerOpen(false)} />}

        <aside
          id="app-nav"
          tabIndex={-1}
          ref={(node) => {
            drawerRef.current = node
          }}
          className={[styles.sidebar, drawerOpen ? styles.sidebarOpen : null].filter(Boolean).join(' ')}
        >
          <nav className={styles.nav} aria-label="Primary">
            {nav.map((item) => (
              <a
                key={item.key}
                href={item.to}
                className={[styles.navLink, item.current === true ? styles.navLinkCurrent : null]
                  .filter(Boolean)
                  .join(' ')}
                aria-current={item.current === true ? 'page' : undefined}
                onClick={() => setDrawerOpen(false)}
              >
                {item.label}
              </a>
            ))}
          </nav>
        </aside>

        <main id={CONTENT_ID} className={styles.content}>
          {children}
        </main>
      </div>
    </>
  )
}
