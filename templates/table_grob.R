# A table rendered in R for a slide (gridExtra tableGrob): plain black text, a bold header and two horizontal rules,
# the first column left-aligned and the rest right-aligned, optional grey note lines under the table. The PNG is sized to the table, so the deck
# library places it without stretching.
#   source("table_grob.R")
#   table_png(df, "img/group_sizes.png", notes = c("Counts are persons."))
# Use this whenever a chart would only list numbers per item (group sizes, counts per design, estimates per outcome).
# Show the structure of the content in the table itself, so a reader sees what belongs to what:
#   indent   rows that belong to the row above get an indent level (0, 1, 2) in the first column;
#   bold     a group's heading row is bold (often with the other cells empty);
#   spanners a heading over several columns, list(list("Drug A start", 2:3), list("No start", 4:5)), so the column
#            headers under it can be short ("n", "%") instead of repeating the group in every header;
#            a heading wider than its columns widens them evenly instead of being clipped;
#   rules    thin grey lines after these data rows, between groups;
#   wrap     the widest a column may get, in characters, c(Definition = 60); longer cells wrap onto more lines;
#   padding  horizontal and vertical cell padding in points; c(10, 5) for a long table.
#   groups   data rows that are group headings spanning every column, c(1, 5): the first cell's text is drawn bold
#            across the full width, so a long scoped heading ("Found so far · development set, 2024") neither widens
#            the first column nor wraps in it;
#   header   scope lines drawn in regular grey above the table ("Adults starting drug A, 2019-2024 · no interval
#            computed"), wrapped to the table's width; they never outrank the bold column headers the way a bold
#            group or caption row does;
#   slot, min_pt  the slide slot in inches, c(12.3, 5.2), and the smallest table-text size allowed once the PNG is fitted
#            into it. With a slot the function stops when the fitted text falls below min_pt (default 14, the floor
#            for every main-slide table): split the table or shorten its cells.
# Rows are sized from the line pitch measured in the table's font, so cells of three or more lines stay inside their
# rules. A spanning header wider than the columns it spans widens them, since text
# clipped inside a PNG is invisible to the rendered layout check; with a slot, the size floor then decides.
suppressPackageStartupMessages({ library(gridExtra); library(gtable); library(grid) })
# drawn_text.R records the words each exhibit draws (see that file); load it from this file's folder.
local({
  if (exists("drawn_text", mode = "function")) return(invisible())
  sourced <- Filter(Negate(is.null), lapply(sys.frames(), function(frame) frame$ofile))
  script <- grep("^--file=", commandArgs(), value = TRUE)
  here <- if (length(sourced)) dirname(sourced[[length(sourced)]]) else if (length(script)) dirname(sub("^--file=", "", script[1])) else "."
  if (!file.exists(file.path(here, "drawn_text.R"))) stop("source templates/drawn_text.R before this helper")
  sys.source(file.path(here, "drawn_text.R"), envir = globalenv())
})

table_png <- function(df, file, notes = NULL, base_size = 18, family = "Arial", ink = "black", mute = "#595959",
                      align = NULL, res = 220, indent = NULL, bold = NULL, spanners = NULL, rules = NULL, wrap = NULL,
                      padding = c(14, 10), groups = NULL, slot = NULL, min_pt = 14, header = NULL) {
  # Open a font-aware memory device before creating or measuring grid objects.
  ragg::agg_capture(width = 2, height = 2, units = "in", res = 72)
  measurement <- dev.cur()
  on.exit(if (measurement %in% dev.list()) dev.off(measurement), add = TRUE)
  df <- as.data.frame(df, check.names = FALSE, stringsAsFactors = FALSE)
  df[] <- lapply(df, function(x) if (is.numeric(x)) ifelse(is.na(x), "", formatC(x, big.mark = ",", format = if (all(x == round(x), na.rm = TRUE)) "d" else "g")) else as.character(x))
  df[is.na(df)] <- ""
  if (!is.null(wrap)) {   # group-heading rows are drawn across the table later and are never wrapped
    if (is.null(names(wrap))) names(wrap) <- names(df)[seq_along(wrap)]
    body_rows <- setdiff(seq_len(nrow(df)), groups)
    for (k in names(wrap)) df[[k]][body_rows] <- vapply(df[[k]][body_rows], function(s) paste(strwrap(s, wrap[[k]]), collapse = "\n"), "")
    names(df) <- vapply(names(df), function(h) if (h %in% names(wrap)) paste(strwrap(h, wrap[[h]]), collapse = "\n") else h, "")
  }
  if (!is.null(indent)) {   # non-breaking spaces survive tableGrob; each wrapped line gets the same indent
    pad <- strrep(" ", 4 * indent)
    df[[1]] <- mapply(function(s, p) paste0(p, gsub("\n", paste0("\n", p), s, fixed = TRUE)), df[[1]], pad, USE.NAMES = FALSE)
  }
  group_text <- if (length(groups)) df[[1]][groups] else character(0)
  if (length(groups)) df[groups, ] <- ""   # drawn later across the full width
  face <- if (is.null(bold)) rep("plain", nrow(df)) else ifelse(bold, "bold", "plain")
  multi <- any(grepl("\n", as.matrix(df), fixed = TRUE)); multi_head <- any(grepl("\n", names(df), fixed = TRUE))
  hj <- if (is.null(align)) c(0, rep(1, ncol(df) - 1)) else align
  xx <- ifelse(hj == 0, 0.02, 0.995)   # right-aligned text near the cell's right edge, so a header as wide as its column stays inside it
  tt <- ttheme_minimal(base_size = base_size, base_family = family, padding = unit(padding, "pt"),
    core = list(fg_params = list(hjust = rep(hj, each = nrow(df)), x = rep(xx, each = nrow(df)), col = ink,
                                 fontface = rep(face, times = ncol(df))), bg_params = list(fill = NA)),
    colhead = list(fg_params = list(hjust = hj, x = xx, col = ink, fontface = "bold"), bg_params = list(fill = NA)))
  g <- tableGrob(df, rows = NULL, theme = tt)
  # Row heights from the number of lines in each row and the line pitch measured in this font: grid sets wrapped
  # lines about 1.45 x the font size apart, so a fixed 1.22 x per line let cells of three or more lines run over the
  # rule below them.
  text_pt <- function(s, face = "plain") convertHeight(grobHeight(textGrob(s, gp = gpar(fontfamily = family,
    fontsize = base_size, fontface = face))), "pt", valueOnly = TRUE)
  one <- text_pt("Ag"); pitch <- text_pt("Ag\nAg") - one
  descent <- convertHeight(grobDescent(textGrob("Ag", gp = gpar(fontfamily = family, fontsize = base_size))), "pt", valueOnly = TRUE)
  line_pt <- function(n) pmax(n * base_size * 1.22, one + descent + (n - 1) * pitch + 2)
  nlines <- function(x) lengths(regmatches(x, gregexpr("\n", x, fixed = TRUE))) + 1
  g$heights <- unit(line_pt(c(max(nlines(names(df))), apply(as.matrix(df), 1, function(r) max(nlines(r))))) + 2 * padding[2], "pt")
  # with wrapped cells, body text starts at the top of its row (a label sits on its own first line) and headers sit
  # on the rule under them
  for (i in which(g$layout$name == "core-fg")) if (multi) { g$grobs[[i]]$y <- unit(1, "npc") - unit(padding[2], "pt"); g$grobs[[i]]$vjust <- 1 }
  for (i in which(g$layout$name == "colhead-fg")) if (multi_head) { g$grobs[[i]]$y <- unit(padding[2], "pt"); g$grobs[[i]]$vjust <- 0 }
  # text sits inside the cell's padding, so neighbouring columns keep a gap (a right-aligned number never touches the
  # left-aligned text of the next column)
  for (i in which(g$layout$name %in% c("core-fg", "colhead-fg"))) {
    h <- hj[g$layout$l[i]]
    g$grobs[[i]]$x <- if (h == 0) unit(padding[1] / 2, "pt") else if (h == 1) unit(1, "npc") - unit(padding[1] / 2, "pt") else unit(0.5, "npc")
  }
  for (k in seq_along(groups)) {   # group headings across every column, left-aligned and bold
    g <- gtable_add_grob(g, textGrob(trimws(group_text[k]), x = unit(padding[1] / 2, "pt"), hjust = 0,
                                     gp = gpar(fontfamily = family, fontsize = base_size, fontface = "bold", col = ink)),
                         t = groups[k] + 1, l = 1, r = ncol(g), clip = "off", name = paste0("group", groups[k]))
    # a heading wider than the table widens the last column instead of wrapping
    need <- convertWidth(grobWidth(textGrob(trimws(group_text[k]), gp = gpar(fontfamily = family, fontsize = base_size,
                                                                            fontface = "bold"))), "in", valueOnly = TRUE) +
      padding[1] / 72 - convertWidth(sum(g$widths), "in", valueOnly = TRUE)
    if (need > 0) g$widths[ncol(g)] <- g$widths[ncol(g)] + unit(need, "in")
  }
  head_row <- 1; widened <- character(0)
  if (length(spanners)) {   # a row of group headings above the column headers, each underlined across its columns
    g <- gtable_add_rows(g, unit(base_size * 1.25 + 2 * padding[2], "pt"), pos = 0); head_row <- 2
    for (sp in spanners) {
      l <- min(sp[[2]]); r <- max(sp[[2]])
      # the spanner is clipped to the columns it spans, and clipped text never reaches a layout report: a spanner
      # wider than its columns widens them evenly by the shortfall, as a wide group heading widens the last column
      text_in <- convertWidth(grobWidth(textGrob(sp[[1]], gp = gpar(fontfamily = family, fontsize = base_size, fontface = "bold"))), "in", valueOnly = TRUE) +
        padding[1] / 72
      span_in <- convertWidth(sum(g$widths[l:r]), "in", valueOnly = TRUE)
      # the rule below spans 0.04-0.96 of the span, so the text must fit 92% of it
      text_in <- text_in / 0.92
      if (text_in > span_in) {
        g$widths[l:r] <- g$widths[l:r] + unit((text_in - span_in) / (r - l + 1), "in")
        widened <- c(widened, sprintf("spanning header \"%s\" widened columns %d-%d by %.2f in", sp[[1]], l, r, text_in - span_in))
      }
      g <- gtable_add_grob(g, textGrob(sp[[1]], y = 0.58, gp = gpar(fontfamily = family, fontsize = base_size, fontface = "bold", col = ink)),
                           t = 1, l = l, r = r, name = paste0("span", l))
      g <- gtable_add_grob(g, segmentsGrob(0.04, 0.12, 0.96, 0.12, gp = gpar(col = ink, lwd = 0.8)), t = 1, l = l, r = r, name = paste0("spanrule", l))
    }
  }
  rule <- function(g, t, lwd, col = ink) gtable_add_grob(g, segmentsGrob(0, 0, 1, 0, gp = gpar(col = col, lwd = lwd)), t = t, l = 1, r = ncol(g), name = paste0("rule", t))
  g <- rule(g, head_row, 1); g <- rule(g, nrow(g), 1)
  for (i in rules) g <- rule(g, head_row + i, 0.6, "#A6A6A6")
  # Header lines wrap to the table's measured width; note lines wrap to the slot's width when a slot is given (less
  # the 0.3 in the PNG adds around the table), so a narrow table's notes do not end in one-word lines.
  tw <- convertWidth(sum(g$widths), "in", valueOnly = TRUE)
  wrap_lines <- function(n, size, width = tw) {
    words <- strsplit(n, " ")[[1]]; lines <- character(0); cur <- ""
    for (w in words) { t <- if (cur == "") w else paste(cur, w)
      if (cur != "" && convertWidth(grobWidth(textGrob(t, gp = gpar(fontfamily = family, fontsize = size))), "in", valueOnly = TRUE) > width - 0.05) { lines <- c(lines, cur); cur <- w } else cur <- t }
    c(lines, cur)
  }
  head_lines <- unlist(lapply(header, wrap_lines, size = base_size))
  for (k in rev(seq_along(head_lines))) {   # regular grey scope lines above the table, the last one nearest the table
    g <- gtable_add_rows(g, unit(one + descent + 4 + if (k == length(head_lines)) padding[2] else 0, "pt"), pos = 0)
    g <- gtable_add_grob(g, textGrob(head_lines[k], x = unit(padding[1] / 2, "pt"), y = unit(1, "npc"), hjust = 0, vjust = 1,
                                     gp = gpar(fontfamily = family, fontsize = base_size, col = mute)),
                         t = 1, l = 1, r = ncol(g), clip = "off", name = paste0("header", k))
  }
  note_width <- if (is.null(slot)) tw else max(tw, slot[1] - 0.3)
  notew <- 0
  for (n in notes) {
    for (ln in wrap_lines(n, base_size - 2, note_width)) {
      notew <- max(notew, convertWidth(grobWidth(textGrob(ln, gp = gpar(fontfamily = family, fontsize = base_size - 2))), "in", valueOnly = TRUE))
      g <- gtable_add_rows(g, unit(base_size * 1.15, "pt"))
      g <- gtable_add_grob(g, textGrob(ln, x = 0.005, hjust = 0, gp = gpar(fontfamily = family, fontsize = base_size - 2, col = mute)),
                           t = nrow(g), l = 1, r = ncol(g), clip = "off", name = paste0("note", nrow(g)))
    }
  }
  th <- convertHeight(sum(g$heights), "in", valueOnly = TRUE)
  if (!is.null(slot)) {   # the deck library fits the PNG into the slot and never enlarges it past its drawn size
    scale <- min(1, slot[1] / (max(tw, notew + 0.1) + 0.3), slot[2] / (th + 0.3))
    fitted <- base_size * scale   # table text; notes are two points smaller and are not held to the floor
    message(sprintf("%s: table text %.1f pt once fitted to %.1f x %.1f in", file, fitted, slot[1], slot[2]))
    if (fitted < min_pt) stop(sprintf("%s: text falls to %.1f pt in the slot (minimum %g): split the table or shorten its cells%s",
                                      file, fitted, min_pt,
                                      if (length(widened)) paste0(" or spanning headers (", paste(widened, collapse = "; "), ")") else ""))
  }
  invisible(dev.off(measurement))
  dir.create(dirname(file), showWarnings = FALSE, recursive = TRUE)
  ragg::agg_png(file, width = max(tw, notew + 0.1) + 0.3, height = th + 0.3, units = "in", res = res, background = "white")
  output <- dev.cur()
  on.exit(if (output %in% dev.list()) dev.off(output), add = TRUE)
  pushViewport(viewport(x = 0.15 / (max(tw, notew + 0.1) + 0.3), just = "left", width = unit(tw, "in")))
  grid.draw(g); popViewport(); invisible(dev.off())
  drawn_text(file, grob_strings(g), rows = nrow(df) - length(groups))   # body rows; group headings left out
  invisible(file)
}

summary_table_png <- function(found, file, unmeasured = found[0, , drop = FALSE], ...) {
  if (!identical(names(found), names(unmeasured)) || ncol(found) < 1) {
    stop("found and unmeasured summary rows need the same columns")
  }
  heading <- function(text) {
    row <- as.data.frame(as.list(rep("", ncol(found))), stringsAsFactors = FALSE)
    names(row) <- names(found)
    row[[1]] <- text
    row
  }
  if (!nrow(found)) found <- heading("No measured results yet")
  rows <- rbind(heading("Found so far"), found)
  bold <- c(TRUE, rep(FALSE, nrow(found)))
  if (nrow(unmeasured)) {
    rows <- rbind(rows, heading("Not yet measured"), unmeasured)
    bold <- c(bold, TRUE, rep(FALSE, nrow(unmeasured)))
  }
  # Group headings span the table; a scope after a middle dot ("Found so far · development set") fits on one line.
  table_png(rows, file, bold = bold, groups = which(bold), ...)
}

if (sys.nframe() == 0) {   # Rscript table_grob.R: a demonstration table with made-up numbers
  demo <- data.frame(Characteristic = c("Persons", "Age, years", "Under 50", "50 or older", "Female"),
                     n = c(1200, NA, 640, 560, 700), `%` = c("", "", "53.3", "46.7", "58.3"),
                     n2 = c(3450, NA, 1500, 1950, 1700), `%2` = c("", "", "43.5", "56.5", "49.3"), check.names = FALSE)
  names(demo) <- c("Characteristic", "n", "%", "n ", "% ")
  table_png(demo, "img/demo_table.png", indent = c(0, 0, 1, 1, 0), bold = c(FALSE, TRUE, FALSE, FALSE, FALSE),
            spanners = list(list("Drug A start", 2:3), list("No start", 4:5)), rules = 4,
            notes = "Made-up numbers for the demonstration.")
  cat("wrote img/demo_table.png\n")
}
