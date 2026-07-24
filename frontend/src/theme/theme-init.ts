export const THEME_STORAGE_KEY = 'app-theme'

export type Theme = 'light' | 'dark' | 'system'

/**
 * Inlined into index.html and executed BEFORE the first paint, so the page never
 * flashes the wrong theme while the React bundle loads. Deliberately dependency-
 * free and defensive: a blocked or absent localStorage must not break the page.
 */
export const THEME_INIT_SCRIPT = `(function () {
  try {
    var stored = window.localStorage.getItem('${THEME_STORAGE_KEY}');
    if (stored === 'light' || stored === 'dark') {
      document.documentElement.setAttribute('data-theme', stored);
    }
  } catch (e) {
    /* localStorage unavailable (private mode, blocked cookies): fall back to
       the prefers-color-scheme media query already in tokens.css. */
  }
})();`

export function readStoredTheme(): Theme {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY)
    return stored === 'light' || stored === 'dark' ? stored : 'system'
  } catch {
    return 'system'
  }
}

export function persistTheme(theme: Theme): void {
  try {
    if (theme === 'system') {
      window.localStorage.removeItem(THEME_STORAGE_KEY)
    } else {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme)
    }
  } catch {
    /* Non-fatal: the choice simply will not survive a reload. */
  }
}
