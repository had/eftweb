export const donationPeriod = (type, value) =>
  type?.periods?.find((period) => period.value === value) || type?.periods?.[0]

export const carryforwardRows = (filingYear, balances = []) => {
  const incomeYear = filingYear - 1
  return Array.from({ length: 5 }, (_, index) => {
    const origin = incomeYear - 5 + index
    return {
      origin_income_year: origin,
      amount: balances.find((balance) => balance.origin_income_year === origin)?.amount ?? '',
    }
  })
}

export const carryforwardPayload = (rows) =>
  rows
    .filter((row) => String(row.amount).trim() !== '')
    .map((row) => ({
      origin_income_year: row.origin_income_year,
      amount: String(row.amount),
    }))

export const carryforwardSummary = (filingYear, balances) => {
  if (!Array.isArray(balances)) return null
  const prior = balances.filter((balance) => balance.origin_income_year < filingYear - 1)
  const sum = (rows, field) =>
    rows.reduce((total, balance) => total + Number(balance[field] || 0), 0)
  const remaining = sum(balances, 'remaining')
  const expiring = sum(prior, 'expiring')
  const hasOpening = prior.some((balance) => Number(balance.opening) > 0)
  return {
    hasOpening,
    hasCarryforwards: hasOpening || remaining > 0 || expiring > 0,
    used: sum(prior, 'consumed'),
    remaining,
    expiring,
  }
}
