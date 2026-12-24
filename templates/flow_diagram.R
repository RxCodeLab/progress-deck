# Cohort flow diagram: boxes down the left, exclusion boxes to the right, and optionally the study arms at the bottom.
#   source("flow_diagram.R")
#   flow_diagram_png(steps, "img/flow.png", width = 7.2, arms = c("Home exercise\nn = 120", "Usual care\nn = 118"))
# emphasis: indices of the arms drawn with the stronger teal fill (none by default). Returns the box rectangles as fractions of
# the picture (top-left origin: x, y, w, h) in $boxes, to place a highlight from the slide kit.
# steps: list of list(text, exclude = NULL | "text of the excluded box"). Text is wrapped to its box; stops if a word does not fit.
.this_dir <- local({ a <- grep("^--file=", commandArgs(), value = TRUE); o <- Filter(Negate(is.null), lapply(sys.frames(), function(x) x$ofile))
  if (length(o)) dirname(o[[length(o)]]) else if (length(a)) dirname(sub("^--file=", "", a[1])) else "." })
if (!exists("export_png", mode = "function")) source(file.path(.this_dir, "paper_theme.R"))

flow_diagram_png <- function(steps, file, width = 7.2, arms = NULL, main_frac = 0.52, fs = deck_size$body, total_height = NULL, emphasis = NULL) {
  fam <- deck_font(TRUE); lh <- fs * 1.22 / 72; pad <- 0.1; gap <- 0.3
  edge <- 0.16; tot_w <- width; width <- width - 2 * edge   # layout inside the picture pad
  main_w <- width * main_frac; excl_w <- width * 0.4; xm <- 0; xe <- width - excl_w
  txt <- lapply(steps, function(s) wrap_in(s$text, main_w - 2 * pad, fs))
  ex <- lapply(steps, function(s) if (is.null(s$exclude)) NULL else wrap_in(s$exclude, excl_w - 2 * pad, fs))
  h_main <- vapply(txt, function(t) n_lines(t) * lh + 2 * pad, 1)
  h_ex <- vapply(ex, function(t) if (is.null(t)) 0 else n_lines(t) * lh + 2 * pad, 1)
  h_row <- pmax(h_main, h_ex)   # a row is as tall as its taller box; the main box keeps its own height
  arm_w <- if (!is.null(arms)) (main_w - 0.2) / length(arms) else 0
  arm_t <- if (!is.null(arms)) wrap_in(arms, arm_w - 2 * pad, fs) else NULL
  h_arm <- if (!is.null(arms)) max(n_lines(arm_t)) * lh + 2 * pad else 0
  n <- length(steps)
  if (!is.null(ex[[n]])) stop("The last step has no exit: put the exclusion on the step it leaves (", steps[[n]]$text, ")")
  # gap below each main box: at least `gap`, and tall enough that its exclusion box clears the one above it and the top edge
  gaps <- rep(gap, max(n - 1, 0)); Ttop <- 0; prev_bottom <- 0   # y measured downward from the top edge (0 = top)
  for (i in seq_len(n - 1)) {
    if (h_ex[i] > 0) {
      need <- 2 * (prev_bottom + 0.1 + h_ex[i] / 2 - Ttop - h_main[i])   # exclusion centre sits gap/2 below the main box
      gaps[i] <- max(gaps[i], need)
    }
    ym <- Ttop + h_main[i] + gaps[i] / 2
    if (h_ex[i] > 0) prev_bottom <- ym + h_ex[i] / 2
    Ttop <- Ttop + h_main[i] + gaps[i]
  }
  arm_gap <- gap
  height <- sum(h_main) + sum(gaps) + if (!is.null(arms)) arm_gap + h_arm else 0
  # the canvas also holds each exclusion box in full: its bottom edge may lie below the last box (a tall late exclusion)
  tops <- c(0, cumsum(h_main + c(gaps, 0)))[seq_len(n)]
  ex_bottom <- vapply(seq_len(n), function(i) if (h_ex[i] > 0) tops[i] + h_main[i] + (if (i < n) gaps[i] else gap) / 2 + h_ex[i] / 2 else 0, 1)
  height <- max(height, ex_bottom)
  if (!is.null(total_height)) {   # fill the zone by lengthening the arrows between boxes
    slots <- length(gaps) + if (!is.null(arms)) 1 else 0
    extra <- total_height - 2 * edge - height
    if (extra < -0.005) stop("The boxes need ", round(height + 2 * edge, 2), " in but total_height is ", total_height)
    if (slots > 0 && extra > 0) { gaps <- gaps + extra / slots; arm_gap <- arm_gap + extra / slots }
    height <- total_height - 2 * edge
  } else height <- ceiling(height * 100) / 100
  g <- canvas(width, height); y <- height
  boxes <- list(); H_all <- height + 2 * edge
  note <- function(kind, i, x1, x2, ytop, h) boxes[[length(boxes) + 1]] <<- list(kind = kind, index = i, x = (edge + x1) / tot_w, y = (edge + height - ytop) / H_all, w = (x2 - x1) / tot_w, h = h / H_all)
  box <- function(g, x1, x2, ytop, h, lab, fill, line) g +
    annotate("rect", xmin = x1, xmax = x2, ymin = ytop - h, ymax = ytop, fill = fill, colour = line, linewidth = 0.7) +
    annotate("text", x = (x1 + x2) / 2, y = ytop - h / 2, label = lab, size = pt_size(fs), family = fam, lineheight = 1.05, colour = deck_col$ink)
  arrow_v <- function(g, x, y1, y2) g + annotate("segment", x = x, xend = x, y = y1, yend = y2, linewidth = 0.6, colour = deck_col$grey_line, arrow = grid::arrow(length = grid::unit(0.09, "in"), type = "closed"))
  xc <- xm + main_w / 2
  for (i in seq_len(n)) {
    g <- box(g, xm, xm + main_w, y, h_main[i], txt[[i]], deck_col$pale, deck_col$grey_line); note("step", i, xm, xm + main_w, y, h_main[i])
    if (!is.null(ex[[i]])) {
      ym <- y - h_main[i] - gaps[i] / 2
      g <- g + annotate("segment", x = xc, xend = xe, y = ym, yend = ym, linewidth = 0.6, colour = deck_col$grey_line, arrow = grid::arrow(length = grid::unit(0.09, "in"), type = "closed"))
      g <- box(g, xe, width, ym + h_ex[i] / 2, h_ex[i], ex[[i]], "#FFFFFF", deck_col$grey_line); note("exclusion", i, xe, width, ym + h_ex[i] / 2, h_ex[i])
    }
    if (i < n) { g <- arrow_v(g, xc, y - h_main[i], y - h_main[i] - gaps[i]); y <- y - h_main[i] - gaps[i] }
    else y <- y - h_main[i]
  }
  if (!is.null(arms)) {
    na <- length(arms); y_arm <- y - arm_gap
    x1 <- (seq_len(na) - 1) * (arm_w + if (na > 1) 0.2 / (na - 1) else 0); x2 <- x1 + arm_w; cx <- (x1 + x2) / 2
    if (na == 1) g <- arrow_v(g, xc, y, y_arm)
    else {   # a stem, a bar over the arms and one arrow into every arm
      ymid <- y - arm_gap / 2
      g <- g + annotate("segment", x = xc, xend = xc, y = y, yend = ymid, linewidth = 0.6, colour = deck_col$grey_line) +
        annotate("segment", x = min(cx), xend = max(cx), y = ymid, yend = ymid, linewidth = 0.6, colour = deck_col$grey_line)
      for (k in seq_len(na)) g <- arrow_v(g, cx[k], ymid, y_arm)
    }
    y <- y_arm
    for (k in seq_len(na)) {
      on <- k %in% emphasis
      g <- box(g, x1[k], x2[k], y, h_arm, arm_t[k], if (on) deck_col$teal_bg else deck_col$pale, if (on) deck_col$teal else deck_col$grey_line)
      note("arm", k, x1[k], x2[k], y, h_arm)
    }
  }
  export_canvas(g, file, width, height, edge)
  invisible(list(file = file, width = tot_w, height = height + 2 * edge, boxes = boxes))
}

if (sys.nframe() == 0) {
  deck_font()
  steps <- list(list(text = "Hip fracture surgery, age 65 or older (n = 640)", exclude = "Not discharged home (n = 190)"),
                list(text = "Discharged home (n = 450)", exclude = "Missing baseline walking test (n = 212)"),
                list(text = "Eligible with baseline test (n = 238)"))
  flow_diagram_png(steps, file.path(Sys.getenv("TMPDIR", tempdir()), "demo_flow.png"), arms = c("Home exercise\nn = 120", "Usual care\nn = 118"))
}
