# Separate growth rate for each epidemic window (the main analysis shares one rate).
# Run from the repo root after build_timeseries.py: Rscript analysis/growth_by_window.R
suppressPackageStartupMessages(library(epigrowthfit))
ts <- file.path("data", "timeseries", "rebuilt")
files <- c(Manual = "manual.csv", A = "textract_automated.csv", C = "textract_corrected.csv")
rows <- list()
for (disease in c("Measles", "Chickenpox")) for (k in 1:2) for (v in names(files)) {
  w <- list(c(34, 64), c(94, 126))[[k]]
  d <- read.csv(file.path(ts, files[[v]]))
  df <- data.frame(time = as.numeric(d$Row), x = as.numeric(d[[disease]]))
  df <- df[complete.cases(df), ]
  fit <- egf(egf_model(curve = "logistic"), formula_ts = cbind(time, x) ~ 1,
             formula_windows = cbind(start, end) ~ 1, data_ts = df,
             data_windows = data.frame(start = w[1], end = w[2]))
  ci <- exp(as.numeric(confint(fit)[1, 1:2]))
  rows[[length(rows) + 1]] <- data.frame(disease = disease, window = k, version = v,
    r = exp(unname(coef(fit, full = FALSE)[1])), r_lo = ci[1], r_hi = ci[2],
    converged = fit$optimizer_out$convergence == 0)
}
tab <- do.call(rbind, rows)
write.csv(tab, file.path("data", "analysis_intermediates", "rebuilt", "growth_by_window.csv"), row.names = FALSE)
print(tab, digits = 3)
