import test from 'node:test'
import assert from 'node:assert/strict'
import {
  isUiPreviewEnabled,
  isRenderReviewerDemo,
  PREVIEW_DATASET_ID,
  uiPreviewAdapter,
} from '../src/api/uiPreview.js'

test('enables the temporary-storage notice only for the reviewer demo build', () => {
  assert.equal(isRenderReviewerDemo({ VITE_RENDER_REVIEWER_DEMO: 'true' }), true)
  assert.equal(isRenderReviewerDemo({ VITE_RENDER_REVIEWER_DEMO: 'false' }), false)
  assert.equal(isRenderReviewerDemo({}), false)
})

test('enables UI preview only for a development build with the explicit flag', () => {
  assert.equal(isUiPreviewEnabled({ DEV: true, VITE_UI_PREVIEW: 'true' }), true)
  assert.equal(isUiPreviewEnabled({ DEV: true, VITE_UI_PREVIEW: 'false' }), false)
  assert.equal(isUiPreviewEnabled({ DEV: true }), false)
})

test('never enables UI preview in a production build, even when the flag is true', () => {
  assert.equal(isUiPreviewEnabled({ DEV: false, PROD: true, VITE_UI_PREVIEW: 'true' }), false)
  assert.equal(isUiPreviewEnabled({ PROD: true, VITE_UI_PREVIEW: 'true' }), false)
})

test('the preview adapter provides only labelled sample dataset responses locally', async () => {
  const result = await uiPreviewAdapter({ url: '/datasets', method: 'get' })
  assert.equal(result.status, 200)
  assert.equal(result.data[0].datasetId, PREVIEW_DATASET_ID)
  assert.match(result.data[0].fileName, /^demo-/)
})

test('the preview adapter rejects authentication requests without sending them', async () => {
  await assert.rejects(
    uiPreviewAdapter({ url: '/auth/login', method: 'post', data: '{}' }),
    error => error.response.status === 503 && /disabled in UI preview/.test(error.message),
  )
})

test('the preview adapter provides labelled profile and missingness summaries for the sample dataset', async () => {
  const [profile, missingness] = await Promise.all([
    uiPreviewAdapter({ url: `/datasets/${PREVIEW_DATASET_ID}/profile`, method: 'post', data: '{}' }),
    uiPreviewAdapter({ url: `/datasets/${PREVIEW_DATASET_ID}/missingness`, method: 'post', data: '{}' }),
  ])

  assert.equal(profile.data.row_count, 13)
  assert.equal(profile.data.duplicate_row_count, 1)
  assert.equal(profile.data.columns.find(column => column.name === 'Sales').missing_count, 1)
  assert.equal(profile.data.source.sha256, 'demo-preview-only')
  assert.equal(missingness.data.missing_cell_count, 1)
  assert.equal(missingness.data.rows_with_missing_count, 1)
})
