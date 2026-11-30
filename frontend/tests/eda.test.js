import test from 'node:test'
import assert from 'node:assert/strict'
import { buildEdaChartData, getEdaColumns } from '../src/utils/eda.js'

test('identifies numeric, date-like, categorical, and empty columns from actual records', () => {
  const records = [
    { amount: 4, day: '2026-01-01', group: 'A', empty: null },
    { amount: null, day: '2026-01-02', group: 'B', empty: '' },
  ]

  assert.deepEqual(getEdaColumns(['amount', 'day', 'group', 'empty'], records), {
    numeric: ['amount'],
    categorical: ['group'],
    date: ['day'],
    all: ['amount', 'day', 'group', 'empty'],
  })
})

test('aggregates row counts and numeric values by a category', () => {
  const records = [
    { group: 'A', amount: 2 },
    { group: 'A', amount: 4 },
    { group: 'B', amount: 10 },
    { group: 'B', amount: null },
  ]

  assert.deepEqual(
    buildEdaChartData({ records, xColumn: 'group', yColumn: 'amount', chartType: 'bar', aggregation: 'count' }).data,
    [{ label: 'A', value: 2, firstSeen: 0 }, { label: 'B', value: 2, firstSeen: 2 }],
  )
  assert.deepEqual(
    buildEdaChartData({ records, xColumn: 'group', yColumn: 'amount', chartType: 'bar', aggregation: 'average' }).data,
    [{ label: 'A', value: 3, firstSeen: 0 }, { label: 'B', value: 10, firstSeen: 2 }],
  )
})

test('bins numeric values into a histogram and handles a constant column', () => {
  const records = [{ value: 5 }, { value: 5 }, { value: null }]
  const result = buildEdaChartData({ records, xColumn: 'value', chartType: 'histogram' })

  assert.equal(result.sourceCount, 2)
  assert.deepEqual(result.data, [{ label: '5', value: 2, lower: 5, upper: 5 }])
})

test('limits scatter points and reports omitted observations', () => {
  const records = Array.from({ length: 5 }, (_, index) => ({ x: index, y: index * 2 }))
  const result = buildEdaChartData({
    records,
    xColumn: 'x',
    yColumn: 'y',
    chartType: 'scatter',
    maxPoints: 3,
  })

  assert.equal(result.data.length, 3)
  assert.equal(result.sourceCount, 5)
  assert.equal(result.omitted, 2)
})
