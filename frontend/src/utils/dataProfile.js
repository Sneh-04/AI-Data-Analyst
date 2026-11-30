function isMissing(value) {
  return value == null || (typeof value === 'string' && value.trim() === '')
}

function dateLike(values) {
  const nonEmpty = values.filter(value => !isMissing(value))
  if (nonEmpty.length === 0) return false
  const matches = nonEmpty.filter(value => {
    if (typeof value !== 'string' || !/[-/]|[A-Za-z]/.test(value)) return false
    return !Number.isNaN(Date.parse(value))
  })
  return matches.length / nonEmpty.length >= 0.5
}

function formatNumber(value) {
  return typeof value === 'number' && Number.isFinite(value)
    ? new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(value)
    : '—'
}

export function getColumnProfiles(headers, records, numericStats, categoricalStats) {
  return headers.map(name => {
    const values = records.map(record => record[name])
    const present = values.filter(value => !isMissing(value))
    const uniqueCount = new Set(present.map(value => `${typeof value}:${String(value)}`)).size
    const missingCount = values.length - present.length
    const numeric = Object.prototype.hasOwnProperty.call(numericStats, name)
      || (present.length > 0 && present.every(value => typeof value === 'number'))
    const categorical = Object.prototype.hasOwnProperty.call(categoricalStats, name)
    const kind = numeric
      ? 'Numeric'
      : present.length > 0 && present.every(value => typeof value === 'boolean')
        ? 'Boolean'
        : dateLike(present)
          ? 'Date / time'
          : present.length > 0 && present.every(value => typeof value === 'string')
            ? uniqueCount <= Math.max(20, Math.ceil(present.length * 0.05)) ? 'Categorical' : 'Text'
            : categorical ? 'Categorical' : 'Unknown'
    const stats = numericStats[name]
    const category = categoricalStats[name]
    let summary = 'No populated values'
    if (stats) {
      summary = `Mean ${formatNumber(stats.mean)} · median ${formatNumber(stats.median)} · range ${formatNumber(stats.min)}–${formatNumber(stats.max)}`
    } else if (category) {
      summary = `Top value: ${String(category.top_value)} · ${Number(category.unique_count).toLocaleString()} unique`
    } else if (present.length > 0 && kind === 'Date / time') {
      summary = `${uniqueCount.toLocaleString()} distinct date-like values`
    } else if (present.length > 0) {
      summary = `${uniqueCount.toLocaleString()} distinct values`
    }

    return {
      name,
      kind,
      missingCount,
      missingPercent: values.length === 0 ? 0 : (missingCount / values.length) * 100,
      uniqueCount,
      summary,
      stats,
      category,
    }
  })
}
