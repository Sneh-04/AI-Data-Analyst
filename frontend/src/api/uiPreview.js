export function isUiPreviewEnabled(env) {
  return env?.DEV === true && env?.VITE_UI_PREVIEW === 'true'
}

export function isRenderReviewerDemo(env) {
  return env?.VITE_RENDER_REVIEWER_DEMO === 'true'
}

export const UI_PREVIEW_ENABLED = isUiPreviewEnabled(import.meta.env)
export const RENDER_REVIEWER_DEMO = isRenderReviewerDemo(import.meta.env)
export const PREVIEW_DATASET_ID = 9001

export const PREVIEW_RECORDS = [
  { Date: '2024-01-01', Region: 'North', Channel: 'Online', Sales: 12000, AdSpend: 2400 },
  { Date: '2024-02-01', Region: 'South', Channel: 'Retail', Sales: 15000, AdSpend: 2800 },
  { Date: '2024-03-01', Region: 'West', Channel: 'Online', Sales: 13200, AdSpend: 2600 },
  { Date: '2024-04-01', Region: 'North', Channel: 'Retail', Sales: 18000, AdSpend: 3200 },
  { Date: '2024-05-01', Region: 'South', Channel: 'Online', Sales: null, AdSpend: 3000 },
  { Date: '2024-06-01', Region: 'West', Channel: 'Retail', Sales: 21000, AdSpend: 3700 },
  { Date: '2024-07-01', Region: 'North', Channel: 'Online', Sales: 24000, AdSpend: 4000 },
  { Date: '2024-08-01', Region: 'South', Channel: 'Retail', Sales: 22600, AdSpend: 3900 },
  { Date: '2024-09-01', Region: 'West', Channel: 'Online', Sales: 27500, AdSpend: 4500 },
  { Date: '2024-10-01', Region: 'North', Channel: 'Retail', Sales: 30500, AdSpend: 5100 },
  { Date: '2024-11-01', Region: 'South', Channel: 'Online', Sales: 28700, AdSpend: 4800 },
  { Date: '2024-12-01', Region: 'West', Channel: 'Retail', Sales: 34000, AdSpend: 5600 },
  { Date: '2024-12-01', Region: 'West', Channel: 'Retail', Sales: 34000, AdSpend: 5600 },
]

const PREVIEW_HEADERS = Object.keys(PREVIEW_RECORDS[0])
const PREVIEW_FILE_NAME = 'demo-quarterly-sales.csv'

function copyRecords(records = PREVIEW_RECORDS) {
  return records.map(record => ({ ...record }))
}

function parseBody(data) {
  if (typeof data !== 'string') return data || {}
  try {
    return JSON.parse(data)
  } catch {
    return {}
  }
}

function response(config, data, status = 200, headers = {}) {
  return Promise.resolve({
    config,
    data,
    headers,
    status,
    statusText: status === 204 ? 'No Content' : 'OK',
    request: null,
  })
}

function errorResponse(config, status, message) {
  return response(config, { message }, status).then(result => Promise.reject({
    config,
    response: result,
    message,
    isAxiosError: true,
  }))
}

function numericStats(records) {
  const result = {}
  PREVIEW_HEADERS.forEach(column => {
    const values = records.map(record => record[column]).filter(value =>
      typeof value === 'number' && Number.isFinite(value))
    if (values.length === 0) return
    const sorted = [...values].sort((a, b) => a - b)
    const mean = values.reduce((sum, value) => sum + value, 0) / values.length
    const variance = values.length > 1
      ? values.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (values.length - 1)
      : 0
    result[column] = {
      count: values.length,
      mean: Number(mean.toFixed(2)),
      std: Number(Math.sqrt(variance).toFixed(2)),
      min: sorted[0],
      '25%': sorted[Math.floor((sorted.length - 1) * 0.25)],
      '50%': sorted[Math.floor((sorted.length - 1) * 0.5)],
      '75%': sorted[Math.floor((sorted.length - 1) * 0.75)],
      max: sorted.at(-1),
      median: sorted[Math.floor((sorted.length - 1) * 0.5)],
      skewness: null,
      kurtosis: null,
    }
  })
  return result
}

function categoricalStats(records) {
  const result = {}
  PREVIEW_HEADERS.forEach(column => {
    const values = records.map(record => record[column]).filter(value =>
      value !== null && value !== undefined && value !== '' && typeof value !== 'number')
    if (values.length === 0) return
    const counts = new Map()
    values.forEach(value => counts.set(String(value), (counts.get(String(value)) || 0) + 1))
    const distribution = Object.fromEntries([...counts.entries()]
      .sort((left, right) => right[1] - left[1])
      .slice(0, 10)
      .map(([value, count]) => [value, {
        count,
        percentage: Number(((count / values.length) * 100).toFixed(2)),
      }]))
    result[column] = {
      unique_count: counts.size,
      top_value: Object.keys(distribution)[0] || 'N/A',
      distribution,
    }
  })
  return result
}

function correlationStats(records) {
  const columns = Object.keys(numericStats(records))
  const correlation = {}
  columns.forEach(left => {
    correlation[left] = {}
    columns.forEach(right => {
      const pairs = records
        .filter(record => Number.isFinite(record[left]) && Number.isFinite(record[right]))
        .map(record => [record[left], record[right]])
      const leftMean = pairs.reduce((sum, pair) => sum + pair[0], 0) / (pairs.length || 1)
      const rightMean = pairs.reduce((sum, pair) => sum + pair[1], 0) / (pairs.length || 1)
      const numerator = pairs.reduce((sum, pair) => sum + (pair[0] - leftMean) * (pair[1] - rightMean), 0)
      const leftVariance = pairs.reduce((sum, pair) => sum + (pair[0] - leftMean) ** 2, 0)
      const rightVariance = pairs.reduce((sum, pair) => sum + (pair[1] - rightMean) ** 2, 0)
      const denominator = Math.sqrt(leftVariance * rightVariance)
      correlation[left][right] = denominator === 0 ? null : Number((numerator / denominator).toFixed(3))
    })
  })
  return { correlation }
}

function missingValue(value, sentinels) {
  if (value == null || (typeof value === 'number' && Number.isNaN(value))) return true
  if (typeof value === 'string' && !value.trim()) return true
  return sentinels.some(sentinel => String(sentinel).trim().toLowerCase() === String(value).trim().toLowerCase())
}

function profileDataset(records, sentinels, versionNumber = null) {
  const columns = PREVIEW_HEADERS.map(name => {
    const values = records.map(record => record[name])
    const present = values.filter(value => !missingValue(value, sentinels))
    const missingCount = values.length - present.length
    const uniqueValues = new Set(present.map(value => `${typeof value}:${String(value)}`))
    const numeric = present.length > 0 && present.every(value => typeof value === 'number' && Number.isFinite(value))
    const boolean = present.length > 0 && present.every(value => typeof value === 'boolean')
    const dates = present.length > 0 && present.every(value =>
      typeof value === 'string' && /^\d{4}-\d{2}-\d{2}/.test(value) && !Number.isNaN(Date.parse(value)))
    const type = numeric ? 'numeric' : boolean ? 'boolean' : dates ? 'datetime' : present.length ? 'categorical' : 'unknown'
    let numericStats = null
    let categoricalStats = null
    let datetimeStats = null
    if (numeric) {
      const sorted = [...present].sort((a, b) => a - b)
      const quantile = fraction => sorted[Math.floor((sorted.length - 1) * fraction)]
      const mean = present.reduce((sum, value) => sum + value, 0) / present.length
      numericStats = {
        mean,
        median: quantile(0.5),
        standard_deviation: present.length > 1
          ? Math.sqrt(present.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (present.length - 1))
          : null,
        minimum: sorted[0],
        maximum: sorted.at(-1),
        quartiles: { q1: quantile(0.25), q2: quantile(0.5), q3: quantile(0.75) },
      }
    } else if (present.length && !dates) {
      const frequencies = new Map()
      present.forEach(value => frequencies.set(value, (frequencies.get(value) || 0) + 1))
      const topValues = [...frequencies.entries()]
        .sort((left, right) => right[1] - left[1] || String(left[0]).localeCompare(String(right[0])))
        .slice(0, 10)
      categoricalStats = {
        unique_count: frequencies.size,
        top_values: topValues.map(([value, count]) => ({
          value, count, percentage: (count / present.length) * 100,
        })),
      }
    }
    if (dates) {
      const sortedDates = present.map(value => new Date(value)).sort((a, b) => a - b)
      datetimeStats = {
        minimum: sortedDates[0].toISOString(),
        maximum: sortedDates.at(-1).toISOString(),
        unique_count: uniqueValues.size,
      }
    }
    return {
      name,
      inferred_type: type,
      non_null_count: values.length - missingCount,
      missing_count: missingCount,
      missing_percentage: values.length ? (missingCount / values.length) * 100 : 0,
      sentinel_count: values.filter(value => value != null && missingValue(value, sentinels)).length,
      unique_count: uniqueValues.size,
      constant: present.length > 0 && uniqueValues.size === 1,
      all_missing: values.length > 0 && missingCount === values.length,
      numeric_stats: numericStats,
      categorical_stats: categoricalStats,
      datetime_stats: datetimeStats,
    }
  })
  const missingCellCount = columns.reduce((sum, column) => sum + column.missing_count, 0)
  const rowCount = records.length
  const cellCount = rowCount * columns.length
  return {
    row_count: rowCount,
    column_count: columns.length,
    cell_count: cellCount,
    duplicate_row_count: rowCount - new Set(records.map(record => JSON.stringify(record))).size,
    missing_cell_count: missingCellCount,
    missing_percentage: cellCount ? (missingCellCount / cellCount) * 100 : 0,
    complete_row_count: records.filter(record => PREVIEW_HEADERS.every(column => !missingValue(record[column], sentinels))).length,
    rows_with_missing_count: records.filter(record => PREVIEW_HEADERS.some(column => missingValue(record[column], sentinels))).length,
    estimated_dataframe_memory_bytes: null,
    columns,
    numeric_stats: Object.fromEntries(columns.filter(column => column.numeric_stats).map(column => {
      const stats = column.numeric_stats
      return [column.name, {
        count: column.non_null_count,
        mean: stats.mean,
        std: stats.standard_deviation,
        min: stats.minimum,
        median: stats.median,
        max: stats.maximum,
        q1: stats.quartiles.q1,
        q3: stats.quartiles.q3,
      }]
    })),
    categorical_stats: Object.fromEntries(columns.filter(column => column.categorical_stats).map(column => {
      const stats = column.categorical_stats
      return [column.name, {
        unique_count: stats.unique_count,
        top_value: stats.top_values[0]?.value,
        distribution: Object.fromEntries(stats.top_values.map(item => [String(item.value), {
          count: item.count, percentage: item.percentage,
        }])),
      }]
    })),
    sentinel_cell_count: columns.reduce((sum, column) => sum + column.sentinel_count, 0),
    source: { dataset_id: PREVIEW_DATASET_ID, version_number: versionNumber, sha256: 'demo-preview-only' },
  }
}

function missingnessSummary(records, sentinels, versionNumber = null) {
  const rowCounts = records.map(record => PREVIEW_HEADERS.filter(column =>
    missingValue(record[column], sentinels)).length)
  const columnCounts = PREVIEW_HEADERS.map(name => ({
    name,
    missing_count: records.filter(record => missingValue(record[name], sentinels)).length,
    non_missing_count: records.filter(record => !missingValue(record[name], sentinels)).length,
    sentinel_count: records.filter(record => record[name] != null && missingValue(record[name], sentinels)).length,
  })).map(column => ({
    ...column,
    missing_percentage: records.length ? (column.missing_count / records.length) * 100 : 0,
    missingness_indicator: {
      missing_value: 1,
      observed_value: 0,
      missing_count: column.missing_count,
      observed_count: column.non_missing_count,
    },
  }))
  const summarize = values => [...new Set(values)].sort((a, b) => a - b)
    .map(value => ({ [values === rowCounts ? 'missing_cells_per_row' : 'missing_count_per_column']: value,
      [values === rowCounts ? 'row_count' : 'column_count']: values.filter(item => item === value).length }))
  const patterns = new Map()
  records.forEach(record => {
    const missingColumns = PREVIEW_HEADERS.filter(column => missingValue(record[column], sentinels))
    if (!missingColumns.length) return
    const key = missingColumns.join('|')
    patterns.set(key, (patterns.get(key) || 0) + 1)
  })
  const cooccurrence = new Map()
  patterns.forEach((count, key) => {
    const names = key.split('|')
    for (let left = 0; left < names.length; left += 1) {
      for (let right = left + 1; right < names.length; right += 1) {
        const pair = [names[left], names[right]]
        const pairKey = pair.join('|')
        cooccurrence.set(pairKey, (cooccurrence.get(pairKey) || 0) + count)
      }
    }
  })
  const missingCount = rowCounts.reduce((sum, count) => sum + count, 0)
  const cellCount = records.length * PREVIEW_HEADERS.length
  return {
    row_count: records.length,
    column_count: PREVIEW_HEADERS.length,
    missing_cell_count: missingCount,
    missing_percentage: cellCount ? (missingCount / cellCount) * 100 : 0,
    complete_row_count: rowCounts.filter(count => count === 0).length,
    rows_with_missing_count: rowCounts.filter(count => count > 0).length,
    columns_without_missing: columnCounts.filter(column => column.missing_count === 0).map(column => column.name),
    entirely_missing_columns: columnCounts.filter(column => records.length > 0 && column.missing_count === records.length).map(column => column.name),
    columns: columnCounts,
    column_missingness_distribution: summarize(columnCounts.map(column => column.missing_count)),
    row_missingness_distribution: summarize(rowCounts),
    top_missing_patterns: [...patterns.entries()].map(([key, row_count]) => ({
      columns: key.split('|'), row_count,
    })).sort((left, right) => right.row_count - left.row_count).slice(0, 20),
    top_column_cooccurrence: [...cooccurrence.entries()].map(([key, co_missing_row_count]) => ({
      columns: key.split('|'), co_missing_row_count,
    })).sort((left, right) => right.co_missing_row_count - left.co_missing_row_count).slice(0, 50),
    cooccurrence_skipped_rows: 0,
    sentinel_cell_count: columnCounts.reduce((sum, column) => sum + column.sentinel_count, 0),
    source: { dataset_id: PREVIEW_DATASET_ID, version_number: versionNumber, sha256: 'demo-preview-only' },
    missing_value_semantics: {
      intrinsic_missing: 'null, NaN, and whitespace-only strings',
      sentinels: 'only configured values after trimming and case-folding',
      zero_and_false: 'observed unless explicitly configured as sentinels',
      literal_null_or_nan_text: 'observed unless parsed as a NaN value or explicitly configured',
    },
  }
}

function cleanedRecords(records = PREVIEW_RECORDS) {
  const seen = new Set()
  return records.filter(record => {
    const key = JSON.stringify(record)
    if (seen.has(key)) return false
    seen.add(key)
    return true
  }).map(record => ({
    ...record,
    Sales: record.Sales == null ? 22600 : record.Sales,
  }))
}

function inferenceResult(config) {
  const request = parseBody(config.data)
  const records = PREVIEW_RECORDS.filter(record => Number.isFinite(record[request.target_column]))
  const estimate = records.reduce((sum, record) => sum + record[request.target_column], 0) / records.length
  const makeResult = delta => {
    const shifted = estimate + Number(delta || 0) * 700
    return {
      delta,
      estimate: Number(shifted.toFixed(2)),
      ci_lower: Number((shifted - 1900).toFixed(2)),
      ci_upper: Number((shifted + 1900).toFixed(2)),
      standard_error: 970,
      degrees_of_freedom: 18,
      lambda: 0.12,
    }
  }
  const deltas = Array.isArray(request.deltas) ? request.deltas : [0]
  return {
    results: deltas.map(makeResult),
    naive_single_imputation: makeResult(0),
    missing_fraction: 1 - records.length / PREVIEW_RECORDS.length,
    n_rows_used: records.length,
    subsampled: false,
    method_note: 'Demo preview only; no inference API was called.',
    warnings: ['DEMO PREVIEW — these sample estimates are illustrative, not analysis results.'],
  }
}

function routePreviewRequest(config) {
  const method = (config.method || 'get').toLowerCase()
  const path = new URL(config.url, 'http://preview.local').pathname.replace(/^\/api/, '')
  const request = parseBody(config.data)

  if (path.startsWith('/auth/')) return errorResponse(config, 503, 'Authentication is disabled in UI preview mode.')
  if (path === '/datasets' && method === 'get') {
    return response(config, [{
      datasetId: PREVIEW_DATASET_ID,
      fileName: PREVIEW_FILE_NAME,
      rowCount: PREVIEW_RECORDS.length,
      columnCount: PREVIEW_HEADERS.length,
      deletionStatus: 'ACTIVE',
    }])
  }
  if (path === '/datasets/upload' && method === 'post') {
    return response(config, { datasetId: PREVIEW_DATASET_ID })
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}` && method === 'delete') {
    return response(config, null, 204)
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/records` && method === 'get') {
    return response(config, copyRecords())
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/profile` && method === 'post') {
    const versionNumber = request.versionNumber === 1 ? 1 : null
    return response(config, profileDataset(
      versionNumber === 1 ? cleanedRecords() : PREVIEW_RECORDS,
      Array.isArray(request.sentinelValues) ? request.sentinelValues : [],
      versionNumber,
    ))
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/missingness` && method === 'post') {
    const versionNumber = request.versionNumber === 1 ? 1 : null
    return response(config, missingnessSummary(
      versionNumber === 1 ? cleanedRecords() : PREVIEW_RECORDS,
      Array.isArray(request.sentinelValues) ? request.sentinelValues : [],
      versionNumber,
    ))
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/versions` && method === 'get') {
    return response(config, [{
      versionNumber: 1,
      operation: 'Demo cleaning preview',
      createdAt: '2024-12-15T12:00:00Z',
      operationParams: {},
      diffSummary: {},
    }])
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/clean` && method === 'post') {
    const sourceRecords = Array.isArray(request.records) ? request.records : PREVIEW_RECORDS
    const result = cleanedRecords(sourceRecords)
    return response(config, {
      cleaned_records: result,
      summary: {
        rows_removed: sourceRecords.length - new Set(sourceRecords.map(record => JSON.stringify(record))).size,
        nulls_fixed: 1,
        cleaned_rows: result.length,
        cleaned_nulls: 0,
      },
      repair_log: [{
        row_index: 4,
        column: 'Sales',
        strategy_used: request.strategy === 'multiple' ? 'multiple_imputation' : 'median',
        original_value: null,
        imputed_value: 22600,
        imputation_uncertainty: request.strategy === 'multiple' ? 350 : null,
      }],
      warnings: ['Demo preview only; no cleaning service was called.'],
      repair_log_truncated: false,
    })
  }
  const restoreMatch = path.match(new RegExp(`^/datasets/${PREVIEW_DATASET_ID}/versions/(\\d+)/restore$`))
  if (restoreMatch && method === 'post') {
    const versionNumber = Number(restoreMatch[1])
    return response(config, {
      versionNumber,
      records: versionNumber === 1 ? cleanedRecords() : copyRecords(),
    })
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/stats/numeric` && method === 'post') {
    return response(config, numericStats(request.versionNumber === 1 ? cleanedRecords() : request.records || PREVIEW_RECORDS))
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/stats/categorical` && method === 'post') {
    return response(config, categoricalStats(request.versionNumber === 1 ? cleanedRecords() : request.records || PREVIEW_RECORDS))
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/stats/correlation` && method === 'post') {
    return response(config, correlationStats(request.versionNumber === 1 ? cleanedRecords() : request.records || PREVIEW_RECORDS))
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/health-score` && method === 'post') {
    return response(config, {
      score: 82,
      grade: 'B (Good)',
      completeness: 96.2,
      uniqueness: 92.3,
      consistency: 88,
      outliers_score: 59,
      issues: ['A sample missing value and duplicate row are present.'],
      sentinel_missing_count: 0,
      mnar_signals: [],
      score_trend: 'improving',
      previous_score: 79,
    })
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/health-score/history` && method === 'get') {
    return response(config, [
      { id: 2, score: 82, grade: 'B (Good)', assessedAt: '2024-12-15T12:00:00Z' },
      { id: 1, score: 79, grade: 'C (Fair)', assessedAt: '2024-12-01T12:00:00Z' },
    ])
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/insights` && method === 'post') {
    return response(config, {
      insights: {
        anomalies: ["'Sales' has 1 outlier value in the sample data."],
        trends: ["'Sales' shows a sample upward trend across the displayed period."],
        correlations: ["'Sales' and 'AdSpend' are strongly correlated in the sample."],
        row_count: PREVIEW_RECORDS.length,
        column_count: PREVIEW_HEADERS.length,
      },
      executive_summary: null,
      demo: true,
    })
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/chat` && method === 'post') {
    return response(config, {
      answer: `Demo preview answer for the sample dataset: "${String(request.question || '')}". No assistant API was called.`,
    })
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/forecast` && method === 'post') {
    const periods = Math.min(365, Math.max(1, Number(request.periods) || 14))
    const forecast = Array.from({ length: periods }, (_, index) => ({
      period: index + 1,
      value: Number((34000 + (index + 1) * 850).toFixed(2)),
    }))
    return response(config, {
      model_used: request.model === 'auto' ? 'holt' : request.model || 'holt',
      selection_metric: request.model === 'auto' ? 'MASE' : null,
      selection_message: null,
      model_comparison: {
        holt: { mape: 8.4, rmse: 1650, mase: 0.72 },
        naive: { mape: 12.1, rmse: 2310, mase: 1.08 },
        seasonal_naive: { mape: 10.3, rmse: 2040, mase: 0.93 },
      },
      backtest_splits_used: 3,
      candidates_evaluated: ['holt', 'naive', 'seasonal_naive'],
      seasonal_period: 12,
      meta_features: { length: PREVIEW_RECORDS.length, seasonal_strength: 0.31, trend_strength: 0.78 },
      forecast,
    })
  }
  if (path === `/datasets/${PREVIEW_DATASET_ID}/inference` && method === 'post') {
    return response(config, inferenceResult(config))
  }
  if (path === '/research/v4/summary' && method === 'get') {
    return fetch('/research/v4_summary.json')
      .then(result => {
        if (!result.ok) throw new Error('Unable to load the local research summary asset.')
        return result.json()
      })
      .then(data => response(config, data))
      .catch(error => errorResponse(config, 503, error.message))
  }
  return errorResponse(config, 503, `No demo preview response is configured for ${method.toUpperCase()} ${path}.`)
}

export function uiPreviewAdapter(config) {
  return routePreviewRequest(config)
}

export function getPreviewDataset() {
  return {
    datasetId: PREVIEW_DATASET_ID,
    fileName: PREVIEW_FILE_NAME,
    headers: [...PREVIEW_HEADERS],
    records: copyRecords(),
  }
}
