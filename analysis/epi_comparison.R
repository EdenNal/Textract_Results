# Peaks, growth rates and cross-correlations: manual reference vs Textract
# version A (automated) and version C (corrected from the scans).
# Same methods as the submitted analysis, except that weeks missing in either
# source are treated as missing in both and kept as gaps, not deleted.
# Run from the repo root: Rscript analysis/epi_comparison.R
suppressPackageStartupMessages(library(epigrowthfit))
ts <- file.path("data", "timeseries", "rebuilt")
out <- file.path("data", "analysis_intermediates", "rebuilt")
dir.create(out, recursive = TRUE, showWarnings = FALSE)
S <- list(Manual = read.csv(file.path(ts, "manual.csv")),
          A = read.csv(file.path(ts, "textract_automated.csv")),
          C = read.csv(file.path(ts, "textract_corrected.csv")))
stopifnot(all(vapply(S, function(d) identical(as.integer(d$Row), 1:156), logical(1))))
WINDOWS <- list(c(35, 64), c(95, 126))

growth <- function(d, disease) {
  df <- data.frame(time = as.numeric(d$Row), x = as.numeric(d[[disease]]))
  df <- df[complete.cases(df), ]
  fit <- egf(egf_model(curve = "logistic"),
             formula_ts = cbind(time, x) ~ 1, formula_windows = cbind(start, end) ~ 1,
             data_ts = df,
             data_windows = data.frame(start = sapply(WINDOWS, `[`, 1) - 1, end = sapply(WINDOWS, `[`, 2)))
  r <- exp(unname(coef(fit, full = FALSE)[1]))
  ci <- exp(as.numeric(confint(fit)[1, 1:2]))
  top <- exp(fitted(fit)[1, c("log(tinfl)", "log(K)")])  # shared by both windows, like r
  data.frame(r = r, r_lo = ci[1], r_hi = ci[2], Td = log(2) / r, Td_lo = log(2) / ci[2],
             Td_hi = log(2) / ci[1], converged = fit$optimizer_out$convergence == 0,
             tinfl = top[1], K = top[2], row.names = NULL)
}
peak <- function(d, disease, w) {
  df <- data.frame(t = d$Row, y = as.numeric(d[[disease]]))
  df <- df[df$t >= w[1] & df$t <= w[2] & !is.na(df$y), ]
  p <- predict(loess(y ~ t, df, span = 0.4, degree = 2))
  i <- which.max(p)
  data.frame(n = nrow(df), peak_week = df$t[i], peak_cases = p[i])
}
rows <- list()
for (disease in c("Measles", "Chickenpox")) for (v in names(S)) {
  g <- growth(S[[v]], disease)
  for (k in 1:2) {
    p <- peak(S[[v]], disease, WINDOWS[[k]])
    m <- peak(S$Manual, disease, WINDOWS[[k]])
    rows[[length(rows) + 1]] <- cbind(data.frame(disease = disease, window = k, version = v), p,
      data.frame(delta_week = p$peak_week - m$peak_week, delta_cases = p$peak_cases - m$peak_cases,
                 delta_pct = 100 * (p$peak_cases - m$peak_cases) / m$peak_cases), g)
  }
}
tab <- do.call(rbind, rows)
write.csv(tab, file.path(out, "peaks_and_growth.csv"), row.names = FALSE)
print(tab, digits = 4)

lags <- -12:12
pairs <- list(c("Measles", "Chickenpox"), c("Measles", "Meningitis"), c("Chickenpox", "Mumps"))
per_lag <- list(); summ <- list()
for (pr in pairs) for (v in c("A", "C")) {
  m <- S$Manual; t <- S[[v]]
  for (d in pr) { gap <- is.na(m[[d]]) | is.na(t[[d]]); m[[d]][gap] <- NA; t[[d]][gap] <- NA }
  f <- function(z) as.vector(ccf(z[[pr[1]]], z[[pr[2]]], lag.max = 12, plot = FALSE, na.action = na.pass)$acf)
  a <- f(m); b <- f(t); e <- b - a; i <- which.max(abs(e))
  name <- paste(pr, collapse = " vs ")
  per_lag[[length(per_lag) + 1]] <- data.frame(pair = name, version = v, lag = lags, manual = a, textract = b, difference = e)
  summ[[length(summ) + 1]] <- data.frame(pair = name, version = v, lag_M = lags[which.max(a)], lag_T = lags[which.max(b)],
    rho_M = max(a), rho_T = max(b), delta_rho = max(b) - max(a), max_abs = abs(e[i]), lag_at_max = lags[i], rms = sqrt(mean(e^2)))
}
write.csv(do.call(rbind, per_lag), file.path(out, "ccf_per_lag.csv"), row.names = FALSE)
summ <- do.call(rbind, summ)
write.csv(summ, file.path(out, "ccf_summary.csv"), row.names = FALSE)
print(summ, digits = 4)
cat("epigrowthfit", as.character(packageVersion("epigrowthfit")), "|", R.version.string, "\n")
