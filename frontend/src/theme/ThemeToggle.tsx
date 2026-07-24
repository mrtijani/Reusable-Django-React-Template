import { useTheme } from './ThemeProvider'
import styles from './ThemeToggle.module.css'

const NEXT: Record<'light' | 'dark', 'light' | 'dark'> = { light: 'dark', dark: 'light' }

/**
 * A two-state toggle rather than a three-way picker: 'system' is the default a
 * user never has to choose, and the first click simply means "not this one".
 */
export function ThemeToggle() {
  const { resolved, setTheme } = useTheme()
  const next = NEXT[resolved]

  return (
    <button
      type="button"
      className={styles.toggle}
      data-testid="theme-toggle"
      aria-label={`Switch to ${next} theme`}
      onClick={() => setTheme(next)}
    >
      <span aria-hidden="true">{resolved === 'dark' ? '☀' : '☾'}</span>
    </button>
  )
}
