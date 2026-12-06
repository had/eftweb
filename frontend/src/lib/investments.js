// UI visibility only; easyfrenchtax validates and resolves the actual allocation.
export function ifuAllocation(filingYear, amounts) {
  const b = Number(amounts.box_2tr || 0) + Number(amounts.box_2dc || 0)
  const l = Number(amounts.box_2zz || 0)
  const h = Number(amounts.box_2bh || 0)
  const lower = Math.max(0, h - b)
  const upper = Math.min(h, l)
  const deferred = Number(amounts.box_2tt || 0) > 0 || Number(amounts.box_2cg || 0) > 0
  return {
    lower,
    upper,
    needed: Number(filingYear) >= 2026 && !deferred && lower < upper,
  }
}
