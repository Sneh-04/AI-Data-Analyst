import test from 'node:test'
import assert from 'node:assert/strict'
import { buildCleaningRequest, buildImputationRequest } from '../src/api/imputationRequests.js'

test('imputation request contains settings only and defaults preview off', () => {
  const request = buildImputationRequest({
    versionNumber: 2,
    sentinelValues: ['Unknown'],
    identifierColumns: ['record_id'],
    domainConstraints: { age: { minValue: 0, integer: true } },
  })

  assert.deepEqual(request, {
    versionNumber: 2,
    method: 'nfcp_point_fill',
    categoricalPolicy: 'mode',
    sentinelValues: ['Unknown'],
    identifierColumns: ['record_id'],
    domainConstraints: { age: { minValue: 0, integer: true } },
    includePreview: false,
  })
  assert.equal(Object.hasOwn(request, 'records'), false)
})

test('general cleaning request also omits browser rows', () => {
  const request = buildCleaningRequest({
    strategy: 'auto',
    removeDuplicates: true,
    outlierMethod: 'none',
  })

  assert.deepEqual(request, {
    strategy: 'auto',
    remove_duplicates: true,
    outlier_method: 'none',
  })
  assert.equal(Object.hasOwn(request, 'records'), false)
})
