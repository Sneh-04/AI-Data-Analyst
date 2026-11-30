import test from 'node:test'
import assert from 'node:assert/strict'
import { getColumnProfiles } from '../src/utils/dataProfile.js'

test('builds column type, missingness, cardinality, and numeric summaries from dataset data', () => {
  const records = [
    { amount: 10, segment: 'Retail', observed_at: '2026-01-01', flag: true },
    { amount: null, segment: 'Retail', observed_at: '2026-01-02', flag: false },
    { amount: 30, segment: '', observed_at: null, flag: true },
  ]
  const profiles = getColumnProfiles(
    ['amount', 'segment', 'observed_at', 'flag'],
    records,
    {
      amount: { mean: 20, median: 20, min: 10, max: 30 },
    },
    {
      segment: { top_value: 'Retail', unique_count: 1 },
      observed_at: { top_value: '2026-01-01', unique_count: 2 },
    },
  )

  assert.deepEqual(profiles.map(profile => profile.kind), ['Numeric', 'Categorical', 'Date / time', 'Boolean'])
  assert.equal(profiles[0].missingCount, 1)
  assert.ok(Math.abs(profiles[0].missingPercent - 100 / 3) < 1e-10)
  assert.equal(profiles[0].uniqueCount, 2)
  assert.match(profiles[0].summary, /Mean 20/)
  assert.equal(profiles[1].missingCount, 1)
  assert.equal(profiles[1].category.top_value, 'Retail')
  assert.equal(profiles[2].missingCount, 1)
  assert.equal(profiles[3].missingCount, 0)
})

test('does not classify blank or null-only columns as having a data type', () => {
  const [profile] = getColumnProfiles(
    ['empty'],
    [{ empty: null }, { empty: '  ' }],
    {},
    {},
  )

  assert.equal(profile.kind, 'Unknown')
  assert.equal(profile.missingCount, 2)
  assert.equal(profile.uniqueCount, 0)
  assert.equal(profile.summary, 'No populated values')
})
