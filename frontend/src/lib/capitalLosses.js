export const capitalLossRows = (filingYear, balances = []) => {
  const incomeYear = filingYear - 1
  return Array.from({ length: 10 }, (_, index) => {
    const origin = incomeYear - 10 + index
    return {
      origin_income_year: origin,
      amount: balances.find((balance) => balance.origin_income_year === origin)?.amount ?? '',
    }
  })
}

export const capitalLossPayload = (rows) =>
  rows
    .filter((row) => String(row.amount).trim() !== '')
    .map((row) => ({ origin_income_year: row.origin_income_year, amount: String(row.amount) }))
