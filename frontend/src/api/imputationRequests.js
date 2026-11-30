export function buildImputationRequest({
  versionNumber,
  sentinelValues = [],
  identifierColumns = [],
  domainConstraints = {},
  includePreview = false,
}) {
  return {
    ...(versionNumber == null ? {} : { versionNumber }),
    method: 'nfcp_point_fill',
    categoricalPolicy: 'mode',
    sentinelValues,
    identifierColumns,
    domainConstraints,
    includePreview,
  }
}

export function buildCleaningRequest({
  versionNumber,
  strategy,
  removeDuplicates,
  outlierMethod,
  outlierColumns = [],
}) {
  return {
    ...(versionNumber == null ? {} : { versionNumber }),
    strategy,
    remove_duplicates: removeDuplicates,
    outlier_method: outlierMethod,
    ...(outlierMethod !== 'none' && outlierColumns.length > 0
      ? { outlier_columns: outlierColumns }
      : {}),
  }
}
