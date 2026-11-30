export function isCompleteProfileResponse(profile) {
  if (!profile || typeof profile !== 'object' || Array.isArray(profile)) return false
  const counts = ['row_count', 'column_count', 'cell_count', 'duplicate_row_count', 'missing_cell_count']
  if (!counts.every(key => Number.isInteger(profile[key]) && profile[key] >= 0)) return false
  if (!Number.isFinite(profile.missing_percentage) || !Array.isArray(profile.columns)) return false
  if (!profile.numeric_stats || typeof profile.numeric_stats !== 'object' || Array.isArray(profile.numeric_stats)) return false
  if (!profile.categorical_stats || typeof profile.categorical_stats !== 'object' || Array.isArray(profile.categorical_stats)) return false
  return profile.columns.every(column => (
    column
    && typeof column.name === 'string'
    && typeof column.inferred_type === 'string'
    && Number.isInteger(column.non_null_count)
    && Number.isInteger(column.missing_count)
    && Number.isFinite(column.missing_percentage)
    && Number.isInteger(column.unique_count)
    && typeof column.constant === 'boolean'
    && typeof column.all_missing === 'boolean'
  ))
}

export function getProfileState({ loading, error, summary }) {
  if (loading) return 'loading'
  if (error) return 'error'
  if (!summary) return 'unavailable'
  return summary.row_count === 0 ? 'empty' : 'success'
}

export function profileMetricValue(summary, key, state, format = value => String(value)) {
  if (!summary || !['empty', 'success'].includes(state) || summary[key] == null) return '—'
  return format(summary[key])
}

export function noStatisticsMessage(kind, state) {
  if (state === 'empty') return `No data rows are available for ${kind} statistics.`
  return `No ${kind} columns were identified by the profiling service.`
}

export function profileFailureMessage(error) {
  if (error.response?.status === 404) {
    return 'This dataset is unavailable or access has changed. Select another dataset or retry profiling.'
  }
  if (error.response?.status === 413) {
    return 'This dataset exceeds the profiling size limit. Choose a smaller dataset or retry.'
  }
  return error.response?.data?.detail
    || error.response?.data?.message
    || error.message
    || 'Profiling could not be completed. Retry the request.'
}
