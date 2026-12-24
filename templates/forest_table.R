# Forest table: row labels, the estimate and interval as text, and the interval drawn on a log or linear axis with a
# reference line. Drawn in inch coordinates at the size it is placed.
#   source("forest_table.R")
#   forest_table_png(d, "img/forest.png", width = 7.2, ref = 1, log = TRUE, axis_label = "Hazard ratio", header = c("Outcome", "HR (95% CI)"), bold_rows = 1)
# mock = TRUE: rows with NA estimates draw their label and an empty plot row; axes, reference line and text are pale.
# d: data frame with label, est, lo, hi (numeric). Text is formatted "est (lo-hi)" with `digits` decimals.
.this_dir <- local({ a <- grep("^--file=", commandArgs(), value = TRUE); f <- sys.frames(); o <- Filter(Negate(is.null), lapply(f, function(x) x$ofile))
  if (length(o)) dirname(o[[length(o)]]) else if (length(a)) dirname(sub("^--file=", "", a[1])) else "." })
if (!exists("export_png", mode = "function")) source(file.path(.this_dir, "paper_theme.R"))

forest_table_png <- function(d, file, width = 7.2, ref, log = TRUE, header = c("Outcome", "Estimate (95% CI)"), axis_label,
                             ticks = NULL, digits = 2, bold_rows = integer(), row_h = 0.42, total_height = NULL, label_w = NULL, text_w = NULL, plot_w = NULL, favours = NULL, mock = FALSE) {
  if (missing(ref) || length(ref) != 1 || !is.finite(ref) || (log && ref <= 0)) stop("Supply a valid reference value for the selected axis")
  if (missing(axis_label) || length(axis_label) != 1 || !nzchar(trimws(axis_label))) stop("Supply the measure and units in axis_label")
  fam <- deck_font(TRUE); fs <- deck_size$body; n <- nrow(d)
  pad <- 0.16; tot_w <- width; width <- width - 2 * pad   # layout inside the pad
  num <- function(x) formatC(x, format = "f", digits = digits)
  has <- is.finite(d$est) & is.finite(d$lo) & is.finite(d$hi)
  if (!mock && !all(has)) stop("Row(s) ", paste(which(!has), collapse = ", "), " have no estimate; use mock = TRUE for a plot that is not drawn yet")
  d$ci <- ifelse(has, sprintf("%s (%s–%s)", num(d$est), num(d$lo), num(d$hi)), "")
  if (is.null(label_w)) label_w <- max(text_in(c(header[1], d$label), fs, TRUE)) + 0.25
  if (is.null(text_w)) text_w <- max(text_in(c(header[2], d$ci), fs, TRUE)) + 0.25
  if (is.null(plot_w)) plot_w <- width - label_w - text_w - 0.1
  if (plot_w < 1.2) stop("The text columns leave ", round(plot_w, 2), " in for the interval axis; widen the figure or shorten the labels")
  head_h <- 0.42; axis_h <- 0.72
  if (!is.null(total_height)) {
    row_h <- (total_height - 2 * pad - head_h - axis_h) / n   # spread the rows to fill the zone
    if (row_h < 0.26) stop(n, " rows cannot fit in ", total_height, " in: each row would get ", round(row_h, 2), " in, under the 0.26 in that 11 pt text needs. Give the figure more height or fewer rows.")
  }
  height <- head_h + n * row_h + axis_h; height <- if (is.null(total_height)) ceiling(height * 100) / 100 else total_height - 2 * pad
  xc <- label_w; x0 <- label_w + text_w + 0.1; xw <- plot_w - 0.15
  tr <- if (log) base::log else identity
  if (is.null(ticks)) ticks <- if (log) { t <- c(0.1, 0.25, 0.5, 1, 2, 5, 10, 20); if (any(has)) t[t >= min(d$lo[has]) / 1.6 & t <= max(d$hi[has]) * 1.6] else c(0.5, 1, 2) } else pretty(range(c(d$lo[has], d$hi[has], ref)))
  if (!(ref %in% ticks)) ticks <- sort(c(ticks, ref))   # the reference value is always on the axis
  rng <- range(tr(c(ticks, d$lo[has], d$hi[has], ref))); mx <- function(v) x0 + (tr(v) - rng[1]) / diff(rng) * xw
  d$y <- height - head_h - (seq_len(n) - 0.5) * row_h
  d$bold <- seq_len(n) %in% bold_rows; d$face <- ifelse(d$bold, "bold", "plain"); d$col <- ifelse(d$bold, deck_col$teal, deck_col$grey)
  ya <- axis_h - 0.2
  ax <- if (mock) deck_col$rule else deck_col$grey_line; tk <- if (mock) deck_col$arrow else deck_col$grey; hd <- if (mock) deck_col$grey else deck_col$ink
  dd <- d[has, , drop = FALSE]
  g <- canvas(width, height) +
    annotate("text", x = 0, y = height - head_h / 2, label = header[1], hjust = 0, size = pt_size(fs), family = fam, fontface = "bold", colour = hd) +
    annotate("text", x = xc, y = height - head_h / 2, label = header[2], hjust = 0, size = pt_size(fs), family = fam, fontface = "bold", colour = hd) +
    annotate("segment", x = 0, xend = width, y = height - head_h, yend = height - head_h, linewidth = 0.5, colour = ax) +
    annotate("segment", x = mx(ref), xend = mx(ref), y = ya, yend = height - head_h, linetype = "dashed", linewidth = 0.5, colour = ax) +
    geom_segment(data = dd, aes(x = mx(lo), xend = mx(hi), y = y, yend = y, colour = col), linewidth = 0.9) +
    geom_point(data = dd, aes(x = mx(est), y = y, colour = col), shape = 15, size = 3.2) +
    geom_text(data = d, aes(x = 0, y = y, label = label, fontface = face), hjust = 0, size = pt_size(fs), family = fam, colour = if (mock) deck_col$grey else deck_col$ink) +
    geom_text(data = d, aes(x = xc, y = y, label = ci, fontface = face), hjust = 0, size = pt_size(fs), family = fam, colour = if (mock) deck_col$grey else deck_col$ink) +
    annotate("segment", x = mx(min(ticks)), xend = mx(max(ticks)), y = ya, yend = ya, linewidth = 0.5, colour = ax) +
    annotate("segment", x = mx(ticks), xend = mx(ticks), y = ya, yend = ya - 0.07, linewidth = 0.5, colour = ax) +
    annotate("text", x = mx(ticks), y = ya - 0.21, label = format(ticks, trim = TRUE), size = pt_size(deck_size$small), family = fam, colour = deck_col$grey) +
    annotate("text", x = x0 + xw / 2, y = 0.1, label = paste0(axis_label, if (log) " (log scale)" else ""), size = pt_size(deck_size$small), family = fam, colour = deck_col$grey) +
    scale_colour_identity()
  if (!is.null(favours)) g <- g + annotate("text", x = c(mx(ref) - 0.08, mx(ref) + 0.08), y = ya + 0.14, label = favours, hjust = c(1, 0), size = pt_size(deck_size$small), family = fam, colour = deck_col$grey)
  export_canvas(g, file, width, height, pad)
  # highlight boxes for the slide, as fractions of the picture: one per row
  invisible(list(file = file, width = tot_w, height = height + 2 * pad,
                 row_box = function(i) list(x = 0.005, y = (pad + head_h + (i - 1) * row_h) / (height + 2 * pad), w = 0.99, h = row_h / (height + 2 * pad))))
}

if (sys.nframe() == 0) {
  d <- data.frame(label = c("Walking speed regained", "Walks 400 m unaided", "Falls in 6 months", "Readmission", "Home exercise stopped early"),
                  est = c(1.32, 1.18, 0.74, 0.91, 1.60), lo = c(1.05, 0.88, 0.45, 0.60, 0.70), hi = c(1.66, 1.58, 1.22, 1.38, 3.70))
  forest_table_png(d, file.path(tempdir(), "demo_forest.png"), width = 7.2, ref = 1, axis_label = "Hazard ratio", header = c("Outcome", "HR (95% CI)"), bold_rows = 1)
}
