import { expect, type Page } from '@playwright/test'

/**
 * A page that scrolls sideways on a phone is broken, and it is the single most
 * common way a "responsive" layout silently regresses. Screenshot baselines
 * would also catch it, at the cost of per-machine brittleness every generated
 * project inherits; this assertion catches the same failure with none.
 */
export async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const result = await page.evaluate(() => {
    const root = document.documentElement
    if (root.scrollWidth <= root.clientWidth) return null

    // Name the culprit: "the page is 40px too wide" is not actionable on its own.
    const offenders: string[] = []
    for (const element of Array.from(document.querySelectorAll<HTMLElement>('*'))) {
      const box = element.getBoundingClientRect()
      if (box.right > root.clientWidth + 1) {
        offenders.push(`${element.tagName.toLowerCase()}.${element.className || '(no class)'} right=${Math.round(box.right)}`)
      }
      if (offenders.length >= 5) break
    }
    return { scrollWidth: root.scrollWidth, clientWidth: root.clientWidth, offenders }
  })

  expect(
    result,
    result === null
      ? ''
      : `Page scrolls horizontally: ${result.scrollWidth}px content in a ${result.clientWidth}px viewport.\nWidest elements:\n  ${result.offenders.join('\n  ')}`,
  ).toBeNull()
}
