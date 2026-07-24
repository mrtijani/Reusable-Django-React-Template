export function Bad() {
  return (
    <form>
      <input
        type="text"
        value="multi-line raw input"
      />
      <textarea />
      <select>
        <option value="a">a</option>
      </select>
      <table>
        <tbody />
      </table>
      <button
        type="submit"
      >
        Go
      </button>
    </form>
  )
}
