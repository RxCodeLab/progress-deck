# Regression check with synthetic paired times and a supplied analysis interval.
script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
source(file.path(dirname(normalizePath(script)), "..", "..", "templates", "cum_incidence.R"))
time <- c(1, 2, 3, 4, 1, 3, 4, 4)
event <- c(1, 1, 1, 0, 1, 0, 0, 0)
arms <- factor(rep(c("Exercises", "Usual care"), each = 4), levels = c("Exercises", "Usual care"))
sets <- rep(1:4, 2)
calculate <- function(...) cum_incidence_diff(time, event, arms, times = c(2, 5), cluster = sets,
                                              digits = 0, ci_newline = FALSE, ...)
missing <- tryCatch(calculate(), error = conditionMessage)
stopifnot(grepl("pass the joint CI", missing, fixed = TRUE))
joint <- data.frame(time = 2, lower = -0.1, upper = 0.5)
result <- calculate(joint_ci = joint)
stopifnot(identical(result[[4]], c("25 (\u221210 to 50)", "Not estimable")),
          grepl("Exercises minus Usual care", attr(result, "note"), fixed = TRUE),
          grepl("CI from the analysis", attr(result, "note"), fixed = TRUE))
invalid <- tryCatch(calculate(joint_ci = transform(joint, time = 1)), error = conditionMessage)
stopifnot(grepl("for every time", invalid, fixed = TRUE))
missing_joint <- data.frame(time = 2, lower = NA_real_, upper = NA_real_, reason = "matched-set interval unavailable")
explicit <- calculate(joint_ci = missing_joint)
stopifnot(identical(explicit[[4]][1], "25 (CI not estimable)"),
          grepl("matched-set interval unavailable", attr(explicit, "note"), fixed = TRUE))

sparse <- function(events, ...) {
  cum_incidence_diff(rep(1, 8), events, arms, times = 1, digits = 0, ci_newline = FALSE, ...)
}
verify_sparse <- function(result, estimate) {
  stopifnot(identical(result[[4]], paste0(estimate, " (CI not estimable)")),
            all(grepl("CI not estimable", unlist(result[2:3]), fixed = TRUE)),
            grepl("too few observed events or known event-free participants", attr(result, "note"), fixed = TRUE),
            !any(grepl("NA|NaN", unlist(result[2:4]))))
}
verify_sparse(sparse(rep(0, 8)), "0")
verify_sparse(sparse(c(rep(1, 4), rep(0, 4))), "100")
verify_sparse(sparse(c(rep(1, 3), rep(0, 5))), "75")
valid_arm <- data.frame(group = c("Exercises", "Usual care"), time = 1,
                        lower = c(0.3, 0), upper = c(1, 0.6))
valid_joint <- data.frame(time = 1, lower = 0.1, upper = 1)
supplied <- sparse(c(rep(1, 4), rep(0, 4)), arm_ci = valid_arm, joint_ci = valid_joint)
stopifnot(identical(unlist(supplied[2:4], use.names = FALSE),
                    c("100 (30 to 100)", "0 (0 to 60)", "100 (10 to 100)")))
bad_arm <- tryCatch(sparse(rep(0, 8), arm_ci = transform(valid_arm, upper = 1.1)), error = conditionMessage)
bad_joint <- tryCatch(sparse(rep(0, 8), joint_ci = transform(valid_joint, lower = NaN)), error = conditionMessage)
stopifnot(grepl("ordered bounds", bad_arm, fixed = TRUE),
          grepl("ordered bounds", bad_joint, fixed = TRUE))
message("Verified matched and supplied CIs, zero- and all-event cases, sparse bounds and invalid-input rejection.")

# Four participants per arm, with one observed event total.
curve_time <- rep(c(1, 2, 3, 4), 2)
curve_event <- c(1L, rep(0L, 7))
fig <- tempfile(fileext = ".png")
sparse_curve <- cum_incidence_png(curve_time, curve_event, arms, fig, times = 0:4)
stopifnot(file.info(fig)$size > 0,
          identical(sparse_curve$curve$incidence[sparse_curve$curve$time == 2], c(0.25, 0)),
          identical(sparse_curve$risk$count[sparse_curve$risk$time == 2], c(3L, 3L)),
          all(is.na(sparse_curve$curve[c("lower", "upper")])),
          nrow(sparse_curve$ribbon) == 0,
          grepl("Intervals not estimable", sparse_curve$interval_note, fixed = TRUE))
verify_sparse(cum_incidence_diff(curve_time, curve_event, arms, 2, digits = 0, ci_newline = FALSE), "25")
unlink(fig)

# A band is present only after enough events and while enough people are known event-free.
dense_arms <- factor(rep(levels(arms), each = 10), levels = levels(arms))
dense <- cum_incidence_png(rep(rep(c(1, 3), each = 5), 2), rep(rep(1:0, each = 5), 2),
                           dense_arms, fig, times = 0:4)
stopifnot(nrow(dense$ribbon) == 2L, all(dense$ribbon$time == 1), all(dense$ribbon$end == 3),
          grepl("unshaded regions", dense$interval_note, fixed = TRUE))
unlink(fig)
message("Verified unsupported curve bands are omitted while point curves, risk counts and supported bands remain.")

# Two positive-weight participants per arm, with an excluded late censor in each arm.
late_time <- rep(c(1, 2, 9), 2)
late_event <- c(1, 0, 0, 0, 0, 0)
late_arms <- factor(rep(c("Exercises", "Usual care"), each = 3), levels = levels(arms))
late_weights <- rep(c(1.5, 0.5, 0), 2)
late_ticks <- c(0, 1, 2, 5, 9)
figure <- tempfile(fileext = ".png")
weighted <- cum_incidence_png(late_time, late_event, late_arms, figure,
                              weights = late_weights, times = late_ticks)
unlink(figure)
stopifnot(max(weighted$fit$time) == 2,
          max(weighted$curve$time) == 2,
          nrow(weighted$ribbon) == 0,
          identical(unname(weighted$risk$count), rep(c(2L, 2L, 1L), 2)),
          identical(weighted$risk$time, rep(c(0, 1, 2), 2)))
delta <- cum_incidence_diff(late_time, late_event, late_arms, c(2, 5, 9), weights = late_weights)
stopifnot(all(as.matrix(delta[2:3, -1]) == "Not estimable"))
message("Verified weighted fit, curve, counts and contrast stop at fitted follow-up.")
