# Published research comparison

## Representative literature relevant to the project
1. Rubin, D. B. (1987). Multiple Imputation for Nonresponse in Surveys. Wiley. DOI: https://doi.org/10.1002/9780470316696
   - Methodology: classic multiple-imputation framework, proper imputation under a Bayesian model, variance decomposition, and Rubin's rules.
   - Relevance: foundational for proper MI and uncertainty interpretation.
2. van Buuren, S., & Groothuis-Oudshoorn, K. (2011). `mice`: Multivariate Imputation by Chained Equations in R. Journal of Statistical Software. DOI: https://doi.org/10.18637/jss.v045.i03
   - Methodology: chained-equations multiple imputation with predictive mean matching and iterative conditional models.
   - Relevance: directly relevant to the MICE benchmark and chained-equation comparisons.
3. Stekhoven, D. J., & Bühlmann, P. (2012). MissForest — nonparametric missing value imputation for mixed-type data. Bioinformatics. DOI: https://doi.org/10.1093/bioinformatics/btr597
   - Methodology: random-forest-based iterative imputation, mixed-type support, and empirical performance on real data.
   - Relevance: useful comparator for random-forest-based imputation behavior.
4. Azur, M. J., et al. (2011). Multiple imputation by chained equations: what is it and how does it work? International Journal of Methods in Psychiatric Research. DOI: https://doi.org/10.1002/mpr.329
   - Methodology: practical explanation of MICE and common diagnostics.
   - Relevance: methodological background, not a direct head-to-head benchmark.

## Compatibility note
The Phase 5 benchmark is not directly compatible with a published benchmark without matching datasets, split rules, missingness mechanisms, metric definitions, and downstream models. The comparison above is therefore a qualitative method-level comparison rather than a numerical performance benchmark.