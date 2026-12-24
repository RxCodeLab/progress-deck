# Cumulative incidence (1 - Kaplan-Meier) with 95% CIs and unweighted numbers at risk, in Okabe-Ito colours (vermilion for
# the first group, the target arm, then blue, ...) unless `colours` is given. The first two have 3.9:1 and 5.2:1 contrast on
# white and stay apart with red-green colour blindness; the later ones are lighter, so give more than two groups different
# `linetypes` as well. Rising curves; a mock mode draws the same frame with no curves, for a result that does not exist yet.
#   source("cum_incidence.R")
#   cum_incidence_png(time, event, group, "img/incidence.png", times = 0:5, xlab = "Years", width = 7.2, height = 4.4)
#   cum_incidence_mock_png("img/incidence_mock.png", labels = c("Home exercise", "Usual care"), n = c(120, 118), times = 0:5)
#   tab <- cum_incidence_diff(time, event, group, 1:5, time_name = "Year")   # a data frame for the paper table; attr(, "note")
# Times use the same units as time; ymax is a proportion. The first factor level is the target/treated arm: a numeric 0/1
# group sorts 0 first, so pass factor(treatment, levels = c(1, 0)). The fit and unweighted risk counts exclude zero-weight
# rows. The curves and risk counts stop at each fitted group's last follow-up time.
# 1 - Kaplan-Meier is the cumulative incidence of a single event type. With competing risks (for example death before the
# outcome), use the Aalen-Johansen estimator instead (survfit with a multistate factor as the event; survival's "compete"
# vignette). For model-standardised curves, draw the analysis's own estimates.
# With weights or a cluster, CIs use the robust variance, clustered on `cluster` (for example the matched set) when given.
# For two groups with cluster IDs, supply the joint 95% CI from the analysis as joint_ci (time, lower, upper).
# Optional arm_ci supplies analysis-based bounds by group level and time.
# Sparse or invalid default bounds are omitted and explained on the exhibit.
# digits = NULL gives one decimal, or two when every risk is under 5%.
suppressPackageStartupMessages({ library(survival); library(ggplot2); library(grid); library(gridExtra); library(gtable) })
.this_dir <- local({ a <- grep("^--file=", commandArgs(), value = TRUE); o <- Filter(Negate(is.null), lapply(sys.frames(), function(x) x$ofile))
  if (length(o)) dirname(o[[length(o)]]) else if (length(a)) dirname(sub("^--file=", "", a[1])) else "." })
if (!exists("export_png", mode = "function")) source(file.path(.this_dir, "paper_theme.R"))

.cum_incidence_fit <- function(time, event, group, weights, labels, cluster = NULL) {
  n <- length(time)
  if (!is.numeric(time) || !n || any(!is.finite(time) | time < 0)) stop("time must be finite and nonnegative.")
  if (length(event) != n || !(is.numeric(event) || is.logical(event)) || anyNA(event) || any(!event %in% 0:1))
    stop("event must have one 0/1 value per person.")
  if (length(group) != n || anyNA(group)) stop("group must have one nonmissing value per person.")
  group <- if (is.factor(group)) droplevels(group) else factor(group)
  lev <- levels(group)
  if (length(lev) < 2) stop("group must have at least two observed levels.")
  if (is.null(labels)) labels <- lev else {
    if (!is.null(names(labels))) {
      if (anyDuplicated(names(labels)) || !all(lev %in% names(labels))) stop("Named labels must cover every group level.")
      labels <- labels[lev]
    }
    if (length(labels) != length(lev) || anyNA(labels)) stop("Supply one display label per group level.")
  }
  if (!is.null(weights) &&
      (!is.numeric(weights) || length(weights) != n || any(!is.finite(weights) | weights < 0) ||
       any(tapply(weights, group, sum) <= 0))) {
    stop("weights must be finite, nonnegative, and have a positive sum in each group.")
  }
  if (!is.null(cluster) && (length(cluster) != n || anyNA(cluster))) stop("cluster must have one nonmissing value per person.")
  included <- if (is.null(weights)) rep(TRUE, n) else weights > 0
  d <- data.frame(time = time, event = as.integer(event), group = group,
                  weight = if (is.null(weights)) rep(1, n) else weights,
                  cl = if (is.null(cluster)) seq_len(n) else cluster)
  d <- d[included, , drop = FALSE]
  if (is.null(weights) && is.null(cluster)) fit <- survfit(Surv(time, event) ~ group, data = d, conf.int = 0.95) else {
    fit <- survfit(Surv(time, event) ~ group, data = d, weights = weight, cluster = cl, robust = TRUE, conf.int = 0.95)
  }
  list(fit = fit, time = d$time, event = d$event, group = d$group,
       end = tapply(d$time, d$group, max), levels = lev, labels = unname(as.character(labels)))
}

.cum_incidence_times <- function(times) {
  if (!is.numeric(times) || !length(times) || any(!is.finite(times) | times < 0)) stop("times must be finite and nonnegative.")
  sort(unique(times))
}

# Use 1 - Kaplan-Meier only without competing events. Otherwise plot the competing-risk estimator.
cum_incidence_png <- function(time, event, group, file, weights = NULL, cluster = NULL, labels = NULL, times = NULL,
                              xlab = "Time", ylab = "Cumulative incidence", ymax = NULL, colours = NULL, linetypes = NULL,
                              width = 7.2, height = 4.4, base_size = deck_size$body, family = deck_font(TRUE), res = 300,
                              risk_title = "No. at risk", manuscript = FALSE) {
  z <- .cum_incidence_fit(time, event, group, weights, labels, cluster)
  if (is.null(times)) times <- pretty(c(0, if (max(z$time) > 0) max(z$time) else 1), n = 5)
  times <- .cum_incidence_times(times)
  xmax <- max(times); ng <- length(z$levels)
  if (xmax <= 0) stop("The plot needs at least one positive time break.")
  curves <- lapply(seq_len(ng), function(i) {
    f <- z$fit[i]
    d <- data.frame(time = c(0, f$time), incidence = c(0, 1 - f$surv),
                    lower = c(0, 1 - f$upper), upper = c(0, 1 - f$lower))
    end <- min(xmax, z$end[i])
    d <- d[d$time <= end, ]
    if (tail(d$time, 1) < end) d <- rbind(d, transform(tail(d, 1), time = end))
    d$group <- factor(z$levels[i], levels = z$levels)
    d
  })
  interval_reason <- function(i, d, at) {
    included <- z$group == z$levels[i]
    support <- .supported_ci(z$time[included], z$event[included], at)
    .default_ci_reason(d$lower, d$upper, support, c(0, 1))
  }
  steps <- lapply(seq_along(curves), function(i) {
    d <- curves[[i]]
    s <- head(d, -1)
    s$end <- d$time[-1]
    s <- s[s$time < s$end, ]
    # Assess support within the step, after any censoring at its left edge.
    s$reason <- interval_reason(i, s, s$time + (s$end - s$time) / 2)
    s
  })
  bands <- do.call(rbind, steps)
  ribbon <- bands[!nzchar(bands$reason), setdiff(names(bands), "reason")]
  curve <- do.call(rbind, lapply(seq_along(curves), function(i) {
    d <- curves[[i]]
    d[nzchar(interval_reason(i, d, d$time)), c("lower", "upper")] <- NA_real_
    d
  }))
  missing_reasons <- bands$reason[nzchar(bands$reason)]
  interval_note <- NULL
  if (!nrow(bands) || length(missing_reasons)) {
    reason <- if (!nrow(bands)) {
      "no observed follow-up span"
    } else if (all(grepl("^too few", missing_reasons))) {
      "too few events or known event-free participants"
    } else if (all(grepl("^the default", missing_reasons))) {
      "invalid bounds"
    } else {
      "sparse follow-up or invalid bounds"
    }
    lead <- if (nrow(ribbon)) "Intervals not estimable in unshaded regions" else "Intervals not estimable"
    interval_note <- paste0(lead, ":\n", reason, ".")
  }
  if (is.null(ymax)) ymax <- min(1, tail(pretty(c(0, max(curve$upper, curve$incidence, 0.01, na.rm = TRUE)), n = 4), 1))
  if (length(ymax) != 1 || !is.finite(ymax) || ymax <= 0 || ymax > 1) stop("ymax must be a proportion in (0, 1].")
  # Okabe-Ito order unless colours are given (for example colours = c("black", "black"), linetypes = c("solid", "dashed") for print)
  if (is.null(colours)) colours <- rep(c("#D55E00", "#0072B2", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"), length.out = ng)
  if (length(colours) < ng) stop("Supply one colour per group.")
  colours <- colours[seq_len(ng)]
  types <- if (is.null(linetypes)) rep("solid", ng) else rep(linetypes, length.out = ng)
  xscale <- function() scale_x_continuous(breaks = times, limits = c(0, xmax), expand = expansion(mult = 0))
  # right margin: room for half of the widest at-risk count, which is centred on the last break
  rmar <- max(18, (base_size - 0.5) * 0.3 * nchar(format(max(table(z$group)), big.mark = ",")) + 6)
  p <- ggplot(curve, aes(x = time, group = group)) +
    geom_rect(data = ribbon, aes(xmin = time, xmax = end, ymin = lower, ymax = upper, fill = group),
              inherit.aes = FALSE, alpha = 0.13, colour = NA) +
    geom_step(aes(y = incidence, colour = group, linetype = group), linewidth = 1.1, direction = "hv") +
    scale_colour_manual(values = colours, breaks = z$levels, labels = z$labels) +
    scale_fill_manual(values = colours, guide = "none") +
    scale_linetype_manual(values = types, breaks = z$levels, labels = z$labels) + xscale() +
    scale_y_continuous(breaks = pretty(c(0, ymax), n = 4), labels = function(x) paste0(sapply(100 * x, format, trim = TRUE), "%")) +
    coord_cartesian(ylim = c(0, ymax), expand = FALSE) +
    labs(x = xlab, y = ylab, subtitle = if (manuscript) interval_note else NULL) +
    theme_classic(base_size = base_size, base_family = family) +
    theme(axis.text = element_text(colour = "black"), axis.line = element_line(colour = "black"),
          legend.position = "inside", legend.position.inside = c(0.03, 0.97), legend.justification = c(0, 1),
          legend.title = element_blank(), legend.background = element_blank(), legend.key = element_blank(),
          legend.text = element_text(size = base_size - 0.5), legend.key.height = unit(0.9, "lines"),
          legend.margin = margin(0, 0, 0, 0), plot.margin = margin(8, rmar, 4, 8),
          plot.subtitle = element_text(size = base_size - 0.5))
  risk <- do.call(rbind, lapply(seq_len(ng), function(i) {
    ticks <- times[times <= z$end[i]]
    followup <- z$time[z$group == z$levels[i]]
    counts <- vapply(ticks, function(t) sum(followup >= t), integer(1))
    data.frame(time = ticks, row = rep.int(ng - i + 1, length(ticks)), count = counts)
  }))
  risk$lab <- format(risk$count, big.mark = ",", trim = TRUE)
  r <- ggplot(risk, aes(time, row, label = lab)) +
    geom_text(size = (base_size - 0.5) / (72.27 / 25.4), family = family) + xscale() +
    scale_y_continuous(breaks = seq_len(ng), labels = rev(z$labels), limits = c(0.5, ng + 0.5), expand = expansion(mult = 0)) +
    coord_cartesian(clip = "off") + labs(title = risk_title) +
    theme_void(base_size = base_size, base_family = family) +
    theme(axis.text.y = element_text(colour = "black", hjust = 1, size = base_size - 0.5,
                                     margin = margin(r = (base_size - 0.5) * max(c(0L, nchar(risk$lab))) * 0.3 + 8)),
          plot.title = element_text(size = base_size - 1, margin = margin(b = 5)), plot.title.position = "plot",
          plot.margin = margin(2, rmar, 8, 8))
  .ci_assemble(p, r, file, width, height, base_size, ng, res)
  invisible(list(file = file, fit = z$fit, curve = curve, ribbon = ribbon, risk = risk, interval_note = interval_note))
}

# Stack the curve panel over the numbers-at-risk panel and write the PNG at width x height inches.
.ci_assemble <- function(p, r, file, width, height, base_size, ng, res) {
  dir.create(dirname(file), showWarnings = FALSE, recursive = TRUE)
  ragg::agg_png(file, width = width, height = height, units = "in", res = res, background = "white")
  on.exit(dev.off(), add = TRUE)
  pg <- ggplotGrob(p); rg <- ggplotGrob(r)
  pg$widths <- rg$widths <- unit.pmax(pg$widths, rg$widths)
  risk_height <- unit((ng + 1) * (base_size + 5) + 14, "pt")
  grid.draw(arrangeGrob(pg, rg, ncol = 1, heights = unit.c(unit(1, "npc") - risk_height, risk_height)))
  message("wrote ", file, " (", width, " x ", height, " in)")
}

# Mock-up: the frame, axes, legend keys and the numbers at risk at time 0, with no curves, for a result that does not
# exist yet. Place the PNG with figure({ mock: true }) for a visible mock label. n: group sizes at time 0.
cum_incidence_mock_png <- function(file, labels, n = NULL, times = 0:5, xlab = "Time", ylab = "Cumulative incidence", ymax = 0.5,
                                   colours = NULL, width = 7.2, height = 4.4, base_size = deck_size$body, family = deck_font(TRUE), res = 300, risk_title = "No. at risk") {
  ng <- length(labels); xmax <- max(times)
  if (is.null(colours)) colours <- rep(c("#D55E00", "#0072B2", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"), length.out = ng)
  rmar <- 18
  keys <- data.frame(label = labels, y = ymax * (0.97 - 0.075 * (seq_len(ng) - 1)), colour = colours[seq_len(ng)])
  p <- ggplot() +
    annotate("segment", x = xmax * 0.03, xend = xmax * 0.08, y = keys$y, yend = keys$y, colour = keys$colour, linewidth = 1.1) +
    annotate("text", x = xmax * 0.1, y = keys$y, label = keys$label, hjust = 0, size = pt_size(base_size), family = family, colour = deck_col$grey) +
    scale_x_continuous(breaks = times, limits = c(0, xmax), expand = expansion(mult = 0)) +
    scale_y_continuous(breaks = pretty(c(0, ymax), n = 4), labels = function(x) paste0(sapply(100 * x, format, trim = TRUE), "%")) +
    coord_cartesian(ylim = c(0, ymax), expand = FALSE) + labs(x = xlab, y = ylab) +
    theme_classic(base_size = base_size, base_family = family) +
    theme(axis.text = element_text(colour = deck_col$grey), axis.title = element_text(colour = deck_col$grey), axis.line = element_line(colour = deck_col$rule),
          axis.ticks = element_line(colour = deck_col$rule), plot.margin = margin(8, rmar, 4, 8))   # light axes: an empty frame carries no weight
  # the counts at time 0 sit at 0 even when the ticks start later; the other ticks show a dash
  t_all <- sort(unique(c(0, times)))
  risk <- data.frame(time = rep(t_all, ng), row = rep(ng - seq_len(ng) + 1, each = length(t_all)),
                     lab = unlist(lapply(seq_len(ng), function(i) ifelse(t_all == 0, if (is.null(n)) "\u2013" else format(n[i], big.mark = ","), "\u2013"))))
  r <- ggplot(risk, aes(time, row, label = lab)) + geom_text(size = pt_size(base_size), family = family, colour = deck_col$grey) +
    scale_x_continuous(breaks = times, limits = c(0, xmax), expand = expansion(mult = 0)) +
    scale_y_continuous(breaks = seq_len(ng), labels = rev(labels), limits = c(0.5, ng + 0.5), expand = expansion(mult = 0)) +
    coord_cartesian(clip = "off") + labs(title = risk_title) + theme_void(base_size = base_size, base_family = family) +
    theme(axis.text.y = element_text(colour = deck_col$grey, hjust = 1, size = base_size, margin = margin(r = base_size * max(nchar(risk$lab)) * 0.3 + 8)),
          plot.title = element_text(size = base_size, face = "bold", colour = deck_col$grey, margin = margin(b = 5)), plot.title.position = "plot", plot.margin = margin(2, rmar, 8, 8))
  .ci_assemble(p, r, file, width, height, base_size, ng, res)
  invisible(file)
}

.valid_ci <- function(lower, upper, limits) {
  is.finite(lower) & is.finite(upper) & lower < upper & lower >= limits[1] & upper <= limits[2]
}

.analysis_ci <- function(ci, keys, limits, label) {
  fields <- c(keys, "lower", "upper")
  if (!is.data.frame(ci) || !all(fields %in% names(ci)) ||
      !all(vapply(ci[c("time", "lower", "upper")], is.numeric, logical(1))) ||
      any(!is.finite(ci$time) | ci$time < 0) || anyNA(ci[keys]) || anyDuplicated(ci[keys])) {
    stop(label, " needs unique ", paste(keys, collapse = " and "),
         " values, nonnegative numeric time and numeric lower and upper columns.")
  }
  reason <- if ("reason" %in% names(ci)) trimws(as.character(ci$reason)) else rep("", nrow(ci))
  missing_bounds <- is.na(ci$lower) & is.na(ci$upper) & !is.nan(ci$lower) & !is.nan(ci$upper)
  explained <- missing_bounds & !is.na(reason) & nzchar(reason)
  if (any(!.valid_ci(ci$lower, ci$upper, limits) & !explained)) {
    stop(label, " needs finite ordered bounds in [", paste(limits, collapse = ", "),
         "] or two NA bounds with a reason.")
  }
  ci$unavailable <- ifelse(explained, reason, "")
  ci
}

# Count observed events and people known to be event-free at each requested time.
# This is a screening rule for the default approximations, not a coverage guarantee.
.supported_ci <- function(time, event, times) {
  events <- findInterval(times, sort(time[event == 1]))
  censored <- time[event == 0]
  censored_before <- length(censored) - findInterval(-times, sort(-censored))
  events >= 5 & length(time) - events - censored_before >= 5
}

.default_ci_reason <- function(lower, upper, supported, limits) {
  ifelse(!supported, "too few observed events or known event-free participants",
         ifelse(!.valid_ci(lower, upper, limits), "the default interval bounds are invalid", ""))
}

# Use this 1 - Kaplan-Meier contrast only without competing events. Otherwise use the analysis's competing-risk contrast.
cum_incidence_diff <- function(time, event, group, times, weights = NULL, cluster = NULL, labels = NULL, digits = NULL,
                               time_name = "Time", ci_newline = TRUE, joint_ci = NULL, arm_ci = NULL) {
  z <- .cum_incidence_fit(time, event, group, weights, labels, cluster)
  if (length(z$levels) == 2 && !is.null(cluster) && is.null(joint_ci)) {
    stop("Cluster supplied: pass the joint CI from the analysis as joint_ci (time, lower, upper).")
  }
  if (!is.null(joint_ci)) joint_ci <- .analysis_ci(joint_ci, "time", c(-1, 1), "joint_ci")
  if (!is.null(arm_ci)) {
    arm_ci <- .analysis_ci(arm_ci, c("group", "time"), c(0, 1), "arm_ci")
    if (!all(arm_ci$group %in% z$levels)) stop("arm_ci group values must match the input group levels.")
  }
  times <- .cum_incidence_times(times)
  summaries <- lapply(seq_along(z$levels), function(i) {
    s <- summary(z$fit[i], times = times, extend = TRUE)
    included <- z$group == z$levels[i]
    beyond <- times > z$end[i]
    for (k in c("surv", "lower", "upper", "std.err")) s[[k]][beyond] <- NA
    s$supported_ci <- .supported_ci(z$time[included], z$event[included], times)
    s
  })
  if (is.null(digits)) {
    top <- max(vapply(summaries, function(s) max(c(0, 1 - s$lower), na.rm = TRUE), numeric(1)))
    digits <- if (top < 0.05) 2 else 1
  }
  num <- function(x) sub("^-", "\u2212", sub("^-(0(\\.0*)?)$", "\\1", sprintf("%.*f", digits, 100 * x)))
  sep <- if (ci_newline) "\n(" else " ("
  fmt <- function(est, lower, upper, reason) {
    ifelse(!is.finite(est), "Not estimable",
           ifelse(nzchar(reason), paste0(num(est), sep, "CI not estimable)"),
                  paste0(num(est), sep, num(lower), " to ", num(upper), ")")))
  }
  reasons <- character()
  out <- data.frame(times, check.names = FALSE); names(out) <- time_name
  for (i in seq_along(summaries)) {
    s <- summaries[[i]]
    estimate <- 1 - s$surv
    lower <- 1 - s$upper
    upper <- 1 - s$lower
    reason <- .default_ci_reason(lower, upper, s$supported_ci, c(0, 1))
    if (!is.null(arm_ci)) {
      arm <- arm_ci[arm_ci$group == z$levels[i], ]
      index <- match(times, arm$time)
      use <- !is.na(index)
      lower[use] <- arm$lower[index[use]]
      upper[use] <- arm$upper[index[use]]
      reason[use] <- arm$unavailable[index[use]]
    }
    reasons <- c(reasons, reason[is.finite(estimate)], if (any(!is.finite(estimate))) "requested time beyond observed follow-up")
    out[[i + 1]] <- fmt(estimate, lower, upper, reason)
  }
  note <- character()
  if (length(summaries) == 2) {
    a <- summaries[[1]]; b <- summaries[[2]]
    difference <- b$surv - a$surv
    if (is.null(joint_ci)) {
      half <- qnorm(0.975) * sqrt(a$std.err^2 + b$std.err^2)
      lower <- difference - half
      upper <- difference + half
      reason <- .default_ci_reason(lower, upper, a$supported_ci & b$supported_ci, c(-1, 1))
    } else {
      rows <- match(times, joint_ci$time)
      if (any(is.finite(difference) & is.na(rows))) {
        stop("joint_ci must supply a row for every time with an estimate.")
      }
      lower <- joint_ci$lower[rows]
      upper <- joint_ci$upper[rows]
      reason <- joint_ci$unavailable[rows]
    }
    heading <- if (ci_newline) "Difference\npoints (95% CI)" else "Difference (points, 95% CI)"
    out[[heading]] <- fmt(difference, lower, upper, reason)
    reasons <- c(reasons, reason[is.finite(difference)])
    note <- paste0("Difference: ", z$labels[1], " minus ", z$labels[2], ", in percentage points.")
    if (!is.null(joint_ci)) note <- c(note, "Difference CI from the analysis where available.")
  }
  reasons <- unique(reasons[nzchar(reasons)])
  if (length(reasons)) note <- c(note, paste0("Not estimable: ", paste(reasons, collapse = "; "), "."))
  if (length(note)) attr(out, "note") <- paste(note, collapse = " ")
  names(out)[seq_along(z$labels) + 1] <- paste0(z$labels, if (ci_newline) "\n% (95% CI)" else " % (95% CI)")
  out
}

if (sys.nframe() == 0) {   # Rscript cum_incidence.R: made-up data, with follow-up in years
  deck_font()
  set.seed(20261105)
  n <- 2000
  group <- factor(rep(c("Treated", "Control"), each = n / 2), levels = c("Treated", "Control"))
  failure <- rexp(n, rate = ifelse(group == "Treated", 0.04, 0.06))
  censor <- pmin(runif(n, 1, 8), 5)   # administrative end at 5 years
  time <- pmin(failure, censor); event <- as.integer(failure <= censor)
  out <- Sys.getenv("TMPDIR", tempdir())
  cum_incidence_png(time, event, group, file.path(out, "demo_cum_incidence.png"), times = 0:5, xlab = "Years")
  cum_incidence_mock_png(file.path(out, "demo_cum_incidence_mock.png"), labels = c("Treated", "Control"), n = c(1000, 1000), times = 0:5, xlab = "Years")
  print(cum_incidence_diff(time, event, group, 1:5, time_name = "Year"))
}
