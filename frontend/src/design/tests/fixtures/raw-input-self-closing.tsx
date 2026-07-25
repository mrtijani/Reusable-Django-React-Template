import { Button, Input } from '../../index'

// Proves <input/> (self-closing, no space before the slash) is still caught —
// only raw-textarea used to include '/' in its trailing-char class.
export function SelfClosing() {
  return (
    <form>
      <input/>
      <Input />
      <Button type="submit">Go</Button>
    </form>
  )
}
