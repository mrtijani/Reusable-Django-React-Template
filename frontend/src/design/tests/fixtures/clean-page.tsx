import { Button, Field, Input } from '../../index'

export function Good() {
  return (
    <form>
      <Field id="x" label="X">
        {(props) => <Input {...props} />}
      </Field>
      <Button type="submit">Go</Button>
    </form>
  )
}
