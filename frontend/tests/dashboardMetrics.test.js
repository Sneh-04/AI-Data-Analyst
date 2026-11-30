import test from 'node:test'
import assert from 'node:assert/strict'
import { getDashboardMetrics } from '../src/utils/dashboardMetrics.js'

test('calculates missing-cell percentage, completeness, and exact duplicate rows', () => {
  const metrics = getDashboardMetrics(
    ['name', 'score'],
    [
      { name: 'A', score: 2 },
      { name: 'B', score: '' },
      { name: 'B', score: '' },
      { name: 'C', score: null },
    ],
  )

  assert.deepEqual(metrics, {
    rows: 4,
    columns: 2,
    missingPercent: 37.5,
    duplicateRows: 1,
    completeness: 62.5,
  })
})

test('marks percentages unavailable when there are no cells to assess', () => {
  assert.deepEqual(getDashboardMetrics(['name'], []), {
    rows: 0,
    columns: 1,
    missingPercent: null,
    duplicateRows: 0,
    completeness: null,
  })
  assert.deepEqual(getDashboardMetrics([], [{ name: 'A' }]), {
    rows: 1,
    columns: 0,
    missingPercent: null,
    duplicateRows: null,
    completeness: null,
  })
})
