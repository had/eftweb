export const emptyIfiDeclaration = () => ({
  reviewed: false,
  previous_deadline: null,
  current_deadline: null,
  donation_window_confirmed: false,
  deadline_context: '',
  debt_limit_exception_reason: '',
  assets: [],
  debts: [],
  donations: [],
})

export const cloneIfiDeclaration = (value) => JSON.parse(JSON.stringify(value))
export const ifiRowId = () => crypto.randomUUID()

export function ifiTransferCandidates(properties, assets, year) {
  const asOf = `${year}-01-01`
  return properties.map((property) => {
    const existing = assets.find((asset) => asset.source_property_id === property.id)
    const outside =
      (property.acquisition_date && property.acquisition_date > asOf) ||
      (property.sell_date && property.sell_date < asOf)
    const uncertain =
      !property.acquisition_date ||
      property.acquisition_date === asOf ||
      property.sell_date === asOf
    return {
      source_property_id: property.id,
      name: property.name,
      value: property.estimated_value,
      is_principal_home: property.is_principal_home,
      acquisition_date: property.acquisition_date,
      sell_date: property.sell_date,
      existing: Boolean(existing),
      selected: !existing && !outside && !uncertain,
      disabled: Boolean(outside),
      note: outside
        ? 'Not owned on January 1'
        : uncertain
          ? 'Confirm ownership on January 1 before selecting'
          : '',
    }
  })
}

export function applyIfiTransfer(assets, candidates, newId = ifiRowId) {
  const updated = cloneIfiDeclaration(assets)
  for (const candidate of candidates.filter((row) => row.selected && !row.disabled)) {
    const existing = updated.find((row) => row.source_property_id === candidate.source_property_id)
    const values = {
      source_property_id: candidate.source_property_id,
      name: candidate.name,
      value: candidate.value,
      is_principal_home: candidate.is_principal_home,
      ...(candidate.is_principal_home ? { property_kind: 'built' } : {}),
    }
    if (values.is_principal_home) {
      for (const asset of updated) asset.is_principal_home = false
    }
    if (existing) Object.assign(existing, values)
    else updated.push({ id: newId(), property_kind: null, ...values })
  }
  return updated
}
