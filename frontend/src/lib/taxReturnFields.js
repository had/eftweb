import { donationPeriod } from './donations.js'

// Sum cents before rounding the total for each declaration box to whole euros.
export function taxReturnFieldGroups({
  income = [],
  donations = [],
  donationTypes = [],
  ifu = [],
  ifuGroups = [],
  stocks = {},
  annual = {},
  realEstateFortune = null,
} = {}) {
  const groups = []
  const addGroup = (title, entries) => {
    const boxes = new Map()
    for (const { code, label, amount } of entries) {
      const box = boxes.get(code) || { code, labels: new Set(), cents: 0 }
      box.labels.add(label)
      box.cents += Math.round(Number(amount || 0) * 100)
      boxes.set(code, box)
    }
    const fields = [...boxes.values()]
      .map(({ code, labels, cents }) => ({
        code,
        label: [...labels].join(' · '),
        amount: Math.floor((cents + 50) / 100),
      }))
      .filter(({ amount }) => amount > 0)
    if (fields.length) groups.push({ title, fields })
  }

  addGroup(
    'Employment income',
    ['taxpayer1', 'taxpayer2'].map((role, index) => ({
      code: index === 0 ? '1AJ' : '1BJ',
      label: `Employment income · taxpayer ${index + 1}`,
      amount:
        income
          .filter((statement) => statement.taxpayer_role === role)
          .reduce(
            (total, statement) =>
              total + Math.round(Number(statement.known_employment_income || 0) * 100),
            0,
          ) / 100,
    })),
  )

  const pendingDonations = []
  const donationEntries = []
  for (const statement of donations) {
    const type = donationTypes.find((type) => type.code === statement.donation_type)
    const period = donationPeriod(type, statement.payment_period)
    if (!type || !period) throw new Error('Could not match saved donations to filing-year rules.')
    if (!period.tax_return_box) {
      pendingDonations.push(type.label)
      continue
    }
    donationEntries.push({
      code: period.tax_return_box,
      label: type.label,
      amount: statement.amount,
    })
  }
  addGroup('Donations', donationEntries)

  for (const group of ifuGroups) {
    addGroup(
      `Investments · ${group.title}`,
      group.fields
        .filter((field) => !field.conditional)
        .flatMap((field) =>
          ifu.map((statement) => ({
            code: field.code,
            label: field.label,
            amount: statement[field.key],
          })),
        ),
    )
  }

  const stockLabels = {
    '3VG': 'Net capital gain',
    '3VH': 'Net capital loss',
    '1TZ': 'Taxable acquisition gain',
    '1UZ': 'Holding-period allowance',
    '1WZ': '50% allowance',
    '1TT': 'Acquisition gain excess · taxpayer 1',
    '1UT': 'Acquisition gain excess · taxpayer 2',
  }
  addGroup(
    'Stock gains/losses',
    Object.entries(stockLabels).map(([code, label]) => ({ code, label, amount: stocks[code] })),
  )

  addGroup('Property gains', [
    { code: '3VZ', label: 'Already-taxed property gains', amount: annual.box_3vz },
  ])
  addGroup('Rental profit', [
    { code: '4BA', label: 'Net taxable unfurnished rental profit', amount: annual.box_4ba },
  ])

  let ifiNotes = [],
    ifiSourceUrl = null
  if (realEstateFortune && realEstateFortune.status !== 'disabled') {
    if (realEstateFortune.status === 'ready') {
      const filing = realEstateFortune.declaration_fields
      if (filing) {
        ifiNotes = filing.notes || []
        ifiSourceUrl = filing.source_url || null
        if (filing.fields?.length)
          groups.push({ title: 'Real estate fortune · 2042-IFI', fields: filing.fields })
      } else
        ifiNotes = [
          'IFI filing fields are unavailable. Reload to retrieve the latest saved declaration.',
        ]
    } else if (realEstateFortune.status === 'unprepared') {
      ifiNotes = ['Save a reviewed declaration in the IFI tab to prepare its tax return fields.']
    } else {
      ifiNotes = [realEstateFortune.error || 'Could not load IFI filing fields. Please retry.']
    }
  }
  return { groups, pendingDonations: [...new Set(pendingDonations)], ifiNotes, ifiSourceUrl }
}
