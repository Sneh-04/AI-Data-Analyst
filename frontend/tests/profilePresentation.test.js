import test from 'node:test'
import assert from 'node:assert/strict'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import ProfileFailureNotice from '../src/components/ProfileFailureNotice.js'
import {
  getProfileState,
  isCompleteProfileResponse,
  noStatisticsMessage,
  profileFailureMessage,
  profileMetricValue,
} from '../src/utils/profilePresentation.js'

const profileResponse = {
  row_count: 2,
  column_count: 1,
  cell_count: 2,
  duplicate_row_count: 0,
  missing_cell_count: 0,
  missing_percentage: 0,
  columns: [{
    name: 'value',
    inferred_type: 'numeric',
    non_null_count: 2,
    missing_count: 0,
    missing_percentage: 0,
    unique_count: 2,
    constant: false,
    all_missing: false,
  }],
  numeric_stats: { value: { count: 2, mean: 1.5, min: 1, max: 2 } },
  categorical_stats: {},
}

test('accepts a complete profile response with real statistics', () => {
  assert.equal(isCompleteProfileResponse(profileResponse), true)
  assert.equal(
    getProfileState({ loading: false, error: '', summary: profileResponse }),
    'success',
  )
})

test('preserves legitimate zero-valued statistics after a successful response', () => {
  const summary = { ...profileResponse, row_count: 0, missing_cell_count: 0 }

  assert.equal(getProfileState({ loading: false, error: '', summary }), 'empty')
  assert.equal(profileMetricValue(summary, 'row_count', 'empty', value => value.toLocaleString()), '0')
  assert.equal(profileMetricValue(summary, 'missing_cell_count', 'empty', String), '0')
})

test('loading and failed requests never display zero as a profile metric', () => {
  assert.equal(getProfileState({ loading: true, error: '', summary: null }), 'loading')
  assert.equal(getProfileState({ loading: false, error: 'request failed', summary: null }), 'error')
  assert.equal(profileMetricValue(null, 'row_count', 'error', String), '—')
  assert.equal(
    profileFailureMessage({ response: { status: 413 } }),
    'This dataset exceeds the profiling size limit. Choose a smaller dataset or retry.',
  )
})

test('distinguishes empty data from a successful profile without numeric or categorical columns', () => {
  assert.equal(noStatisticsMessage('numeric', 'empty'), 'No data rows are available for numeric statistics.')
  assert.equal(noStatisticsMessage('categorical', 'success'), 'No categorical columns were identified by the profiling service.')
})

test('rejects partial responses and renders a retry action for a profile failure', () => {
  assert.equal(isCompleteProfileResponse({ ...profileResponse, columns: undefined }), false)
  let retries = 0
  const notice = ProfileFailureNotice({
    message: 'Profiling is unavailable.',
    onRetry: () => { retries += 1 },
  })
  const markup = renderToStaticMarkup(notice)
  const retryButton = React.Children.toArray(notice.props.children)
    .find(child => React.isValidElement(child) && child.type === 'button')

  assert.match(markup, /role="alert"/)
  assert.match(markup, /Profiling is unavailable\./)
  assert.match(markup, /Retry profiling/)
  retryButton.props.onClick()
  assert.equal(retries, 1)
})
