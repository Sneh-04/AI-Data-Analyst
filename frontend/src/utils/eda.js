function isMissing(value) {
  return value == null || (typeof value === 'string' && value.trim() === '')
}

function numericValue(value) {
  if (typeof value === 'boolean' || isMissing(value)) return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function dateLike(values) {
  const nonEmpty = values.filter(value => !isMissing(value))
  if (nonEmpty.length === 0) return false
  const matched = nonEmpty.filter(value =>
    typeof value === 'string' && /[-/]|[A-Za-z]/.test(value) && !Number.isNaN(Date.parse(value)))
  return matched.length / nonEmpty.length >= 0.5
}

export function getEdaColumns(headers, records) {
  const numeric = []
  const categorical = []
  const date = []

  headers.forEach(header => {
    const values = records.map(record => record[header]).filter(value => !isMissing(value))
    if (values.length > 0 && values.every(value => numericValue(value) !== null)) numeric.push(header)
    else if (values.length > 0 && dateLike(values)) date.push(header)
    else if (values.length > 0) categorical.push(header)
  })

  return { numeric, categorical, date, all: headers }
}

function categoryKey(value) {
  return `${typeof value}:${String(value)}`
}

function categoryLabel(value) {
  return value == null ? '(blank)' : String(value)
}

function buildHistogram(records, column, bins) {
  const values = records.map(record => numericValue(record[column])).filter(value => value !== null)
  if (values.length === 0) return { data: [], count: 0, omitted: 0 }

  const minimum = values.reduce((current, value) => Math.min(current, value), Infinity)
  const maximum = values.reduce((current, value) => Math.max(current, value), -Infinity)
  const bucketCount = minimum === maximum ? 1 : bins
  const width = bucketCount === 1 ? 0 : (maximum - minimum) / bucketCount
  const buckets = Array.from({ length: bucketCount }, (_, index) => {
    const lower = minimum + index * width
    const upper = index === bucketCount - 1 ? maximum : lower + width
    return {
      label: bucketCount === 1 ? String(minimum) : `${lower.toPrecision(4)}–${upper.toPrecision(4)}`,
      value: 0,
      lower,
      upper,
    }
  })

  values.forEach(value => {
    const index = bucketCount === 1 ? 0 : Math.min(Math.floor((value - minimum) / width), bucketCount - 1)
    buckets[index].value += 1
  })

  return { data: buckets, count: values.length, omitted: 0 }
}

function aggregateByX(records, xColumn, yColumn, aggregation, limit) {
  const groups = new Map()
  records.forEach((record, rowIndex) => {
    const xValue = record[xColumn]
    if (isMissing(xValue)) return
    const key = categoryKey(xValue)
    if (!groups.has(key)) groups.set(key, { label: categoryLabel(xValue), sum: 0, count: 0, firstSeen: rowIndex })
    const group = groups.get(key)
    if (aggregation === 'count') {
      group.count += 1
      return
    }
    const value = numericValue(record[yColumn])
    if (value === null) return
    group.sum += value
    group.count += 1
  })

  let data = [...groups.values()].map(group => ({
    label: group.label,
    value: aggregation === 'count'
      ? group.count
      : group.count === 0
        ? null
        : aggregation === 'average' ? group.sum / group.count : group.sum,
    firstSeen: group.firstSeen,
  }))
  const omitted = Math.max(0, data.length - limit)
  if (omitted > 0) {
    data = [...data].sort((left, right) => (right.value ?? -Infinity) - (left.value ?? -Infinity))
      .slice(0, limit)
      .sort((left, right) => left.firstSeen - right.firstSeen)
  }
  return { data, count: groups.size, omitted }
}

export function buildEdaChartData({
  records,
  xColumn,
  yColumn,
  chartType,
  aggregation = 'rows',
  maxPoints = 500,
  maxCategories = 20,
  bins = 20,
}) {
  if (!Array.isArray(records) || records.length === 0) return { data: [], sourceCount: 0, omitted: 0 }
  if (chartType === 'histogram') {
    const result = buildHistogram(records, xColumn, bins)
    return { data: result.data, sourceCount: result.count, omitted: result.omitted, groupCount: result.data.length }
  }

  if (chartType === 'scatter') {
    const data = records.flatMap((record, index) => {
      const x = numericValue(record[xColumn])
      const y = numericValue(record[yColumn])
      return x === null || y === null ? [] : [{ x, y, label: `Row ${index + 1}` }]
    })
    return {
      data: data.slice(0, maxPoints),
      sourceCount: data.length,
      omitted: Math.max(0, data.length - maxPoints),
      groupCount: null,
    }
  }

  if (aggregation !== 'rows') {
    const result = aggregateByX(records, xColumn, yColumn, aggregation, maxCategories)
    return {
      ...result,
      sourceCount: records.length,
      groupCount: result.count,
    }
  }

  const usable = records.flatMap((record, index) => {
    const value = numericValue(record[yColumn])
    if (value === null || isMissing(record[xColumn])) return []
    return [{ label: categoryLabel(record[xColumn]), value, rowIndex: index }]
  })
  return {
    data: usable.slice(0, maxPoints),
    sourceCount: usable.length,
    omitted: Math.max(0, usable.length - maxPoints),
    groupCount: null,
  }
}
