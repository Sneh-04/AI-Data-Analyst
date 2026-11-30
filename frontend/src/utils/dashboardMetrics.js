function isMissing(value) {
  return value == null || (typeof value === 'string' && value.trim() === '')
}

export function getDashboardMetrics(headers, records) {
  if (headers.length === 0 || records.length === 0) {
    return {
      rows: records.length,
      columns: headers.length,
      missingPercent: null,
      duplicateRows: records.length === 0 ? 0 : null,
      completeness: null,
    }
  }

  const totalCells = headers.length * records.length
  const missingCells = records.reduce(
    (count, record) => count + headers.filter(header => isMissing(record[header])).length,
    0,
  )
  const seen = new Set()
  let duplicateRows = 0
  records.forEach(record => {
    const signature = JSON.stringify(headers.map(header => record[header] ?? null))
    if (seen.has(signature)) duplicateRows += 1
    else seen.add(signature)
  })
  const missingPercent = (missingCells / totalCells) * 100

  return {
    rows: records.length,
    columns: headers.length,
    missingPercent,
    duplicateRows,
    completeness: 100 - missingPercent,
  }
}
