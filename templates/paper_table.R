# A results table drawn as the paper would print it: three horizontal rules (top, under the header, bottom), spanning
# headers with a rule under each span and indented subgroups. Notes are for manuscript output.
#   source("paper_table.R")
#   paper_table_png(df, "img/table.png", width = 7.2, spans = list(list(label = "Home exercise", cols = 2:3)), indent = c(0, 1, 1, 0),
#                   bold = 1, align = c("l", "r", "r"))
# Returns $table_rows: row rectangles (header first) as picture fractions, wrapped header height included.
# df: data frame of character columns (the header is names(df)). cols in spans count df columns. indent, bold: per row.
.this_dir <- local({ a <- grep("^--file=", commandArgs(), value = TRUE); o <- Filter(Negate(is.null), lapply(sys.frames(), function(x) x$ofile))
  if (length(o)) dirname(o[[length(o)]]) else if (length(a)) dirname(sub("^--file=", "", a[1])) else "." })
if (!exists("export_png", mode = "function")) source(file.path(.this_dir, "paper_theme.R"))

paper_table_png <- function(df, file, width = 7.2, spans = NULL, indent = NULL, bold = integer(), align = NULL, notes = NULL, col_w = NULL,
                            fs = deck_size$body, row_h = 0.3, mock = FALSE, manuscript = FALSE) {
  fam <- deck_font(TRUE); df[] <- lapply(df, as.character); nr <- nrow(df); nc <- ncol(df)
  edge <- 0.16; tot_w <- width; width <- width - 2 * edge   # layout inside the picture pad
  if (is.null(indent)) indent <- rep(0, nr)
  if (is.null(align)) align <- c("l", rep("r", nc - 1))
  ind_in <- 0.18
  line_w <- function(x) { l <- unlist(strsplit(as.character(x), "\n", fixed = TRUE)); if (!length(l)) 0 else max(text_in(l, fs, TRUE)) }   # widest line of a cell
  need <- vapply(seq_len(nc), function(j) max(vapply(c(names(df)[j], df[[j]]), line_w, 1)) + 0.3 + if (j == 1) max(indent) * ind_in else 0, 1)
  col_w_user <- col_w
  if (is.null(col_w)) { col_w <- need; if (sum(col_w) < width) col_w[1] <- col_w[1] + width - sum(col_w) }
  # long cells are wrapped to the column width: with automatic widths the widest columns give up space until the table fits
  ind1 <- function(j) if (j == 1) max(indent) * ind_in else 0
  if (sum(col_w) > width + 0.01 && is.null(col_w_user)) {
    minw <- vapply(seq_len(nc), function(j) max(text_in(strsplit(names(df)[j], "[ \n]+")[[1]], fs, TRUE), 0) + 0.31 + ind1(j), 1)   # never narrower than the widest header word
    for (it in 1:200) {
      over <- sum(col_w) - width; if (over <= 0.005) break
      j <- which.max(col_w - minw); if (col_w[j] - minw[j] < 0.005) break
      col_w[j] <- col_w[j] - min(over, col_w[j] - minw[j])
    }
  }
  wrap_cell <- function(x, j) {   # only a cell that does not fit its column is wrapped; a word wider than the column leaves the cell as it was
    if (is.na(x) || !nzchar(x) || line_w(x) <= col_w[j] - 0.3 - ind1(j) + 1e-6) return(x)
    wd <- max(col_w[j] - 0.3 - ind1(j), 0.2)
    tryCatch(wrap_in(x, wd, fs, TRUE), error = function(e) break_long(x, wd))   # a word wider than the column is broken visibly, with a hyphen
  }
  break_long <- function(x, wd) {
    wrap_chars <- function(w) {   # break one unbreakable token at the last character that fits, hyphen at each break
      if (text_in(w, fs, TRUE) <= wd) return(w)
      ch <- strsplit(w, "")[[1]]; out <- character(); cur <- ""
      for (c in ch) { if (nzchar(cur) && text_in(paste0(cur, c, "-"), fs, TRUE) > wd) { out <- c(out, paste0(cur, "-")); cur <- c } else cur <- paste0(cur, c) }
      paste(c(out, cur), collapse = "\n")
    }
    lines <- strsplit(x, "\n", fixed = TRUE)[[1]]
    paste(vapply(lines, function(l) { cur <- ""; res <- character()
      for (w in strsplit(l, " ")[[1]]) { w <- wrap_chars(w); nxt <- if (nzchar(cur)) paste(cur, w) else w
        if (nzchar(cur) && (grepl("\n", w) || text_in(nxt, fs, TRUE) > wd)) { res <- c(res, cur); cur <- w } else cur <- nxt }
      paste(c(res, cur), collapse = "\n") }, ""), collapse = "\n")
  }
  if (sum(col_w) <= width + 0.01) {
    nm <- names(df); nm <- vapply(seq_len(nc), function(j) wrap_cell(nm[j], j), "")
    for (j in seq_len(nc)) df[[j]] <- vapply(df[[j]], wrap_cell, "", j = j, USE.NAMES = FALSE)
    names(df) <- nm
  }
  # after wrapping, every line must fit its column: a column too narrow for even one character still overflows
  for (j in seq_len(nc)) {
    cells <- c(names(df)[j], df[[j]]); room <- col_w[j] - 0.3 - ind1(j)
    over <- cells[vapply(cells, function(x) !is.na(x) && line_w(x) > room + 0.01, TRUE)]
    if (length(over)) stop("Column ", j, " ('", gsub("\n", " ", names(df)[j]), "') is ", round(col_w[j], 2), " in wide but a line of '", gsub("\n", " / ", over[1]), "' still needs ",
                           round(line_w(over[1]) + 0.3 + ind1(j), 2), " in after wrapping. Widen the column or shorten the text.")
  }
  if (sum(col_w) > width + 0.01) stop("The columns need ", round(sum(col_w), 2), " in but the table is ", width, " in wide; widen it or shorten the cells")
  x1 <- c(0, cumsum(col_w))[1:nc]; x2 <- cumsum(col_w)
  xt <- function(j) switch(align[j], l = x1[j] + 0.08, r = x2[j] - 0.08, x1[j] + col_w[j] / 2)
  hj <- function(j) switch(align[j], l = 0, r = 1, 0.5)
  lh <- fs * 1.22 / 72
  rows_h <- function(cells) max(row_h, max(n_lines(as.character(cells))) * lh + 0.1)   # a cell with line breaks makes its row taller
  # spanning headers: wrapped to the span width, so a long label makes the span row taller instead of colliding
  span_txt <- NULL; span_h <- 0
  if (!is.null(spans)) {
    span_txt <- vapply(spans, function(sp) {
      sw <- sum(col_w[sp$cols]) - 0.16
      tryCatch(wrap_in(sp$label, sw, fs, TRUE), error = function(e) stop("Spanning header '", sp$label, "' does not fit its ", round(sw, 2), " in span: ", conditionMessage(e)))
    }, "")
    span_h <- max(row_h, max(n_lines(span_txt)) * lh + 0.1)
  }
  head_h <- rows_h(names(df)); body_h <- vapply(seq_len(nr), function(i) rows_h(df[i, ]), 1)
  if (length(notes) && !manuscript) stop("Table notes require manuscript = TRUE. Keep presentation cues with the affected cells.")
  note_lines <- if (is.null(notes)) character() else wrap_in(notes, width, deck_size$small)
  notes_h <- if (length(note_lines)) sum(n_lines(note_lines)) * deck_size$small * 1.22 / 72 + 0.1 else 0
  height <- ceiling((0.04 + span_h + head_h + sum(body_h) + 0.04 + notes_h) * 100) / 100
  ink <- if (mock) deck_col$grey else deck_col$ink
  g <- canvas(width, height); y <- height - 0.02
  rule <- function(g, yy, w = 1.2) g + annotate("segment", x = 0, xend = width, y = yy, yend = yy, linewidth = w * 0.75, colour = ink)
  g <- rule(g, y)
  if (!is.null(spans)) {
    for (k in seq_along(spans)) {
      sp <- spans[[k]]
      g <- g + annotate("text", x = (x1[min(sp$cols)] + x2[max(sp$cols)]) / 2, y = y - span_h / 2 - 0.01, label = span_txt[k], size = pt_size(fs), family = fam, fontface = "bold", colour = ink, lineheight = 1.05) +
        annotate("segment", x = x1[min(sp$cols)] + 0.08, xend = x2[max(sp$cols)] - 0.08, y = y - span_h + 0.02, yend = y - span_h + 0.02, linewidth = 0.5, colour = ink)
    }
    y <- y - span_h
  }
  g <- g + annotate("text", x = vapply(seq_len(nc), xt, 1), y = y - head_h / 2, label = names(df), hjust = vapply(seq_len(nc), hj, 1), size = pt_size(fs), family = fam, fontface = "bold", colour = ink, lineheight = 1.05)
  y <- y - head_h; g <- rule(g, y - 0.01, 0.8)
  for (i in seq_len(nr)) {
    for (j in seq_len(nc)) g <- g + annotate("text", x = xt(j) + if (j == 1) indent[i] * ind_in else 0, y = y - body_h[i] / 2 - 0.01, label = df[i, j], hjust = hj(j),
                                            size = pt_size(fs), family = fam, fontface = if (i %in% bold) "bold" else "plain", colour = if (mock) deck_col$grey else deck_col$body, lineheight = 1.05)
    y <- y - body_h[i]
  }
  y <- y - 0.02; g <- rule(g, y)
  if (length(note_lines)) g <- g + annotate("text", x = 0, y = y - 0.06, label = paste(note_lines, collapse = "\n"), hjust = 0, vjust = 1, size = pt_size(deck_size$small), family = fam, colour = deck_col$grey, lineheight = 1.05)
  export_canvas(g, file, width, height, edge)
  # row rectangles as fractions of the picture (top-left origin) for a slide highlight: [[1]] is the header (wrapped headers
  # and spanning headers included in its height), then one per body row
  H_all <- height + 2 * edge; tops <- 0.02 + span_h + c(0, head_h, head_h + cumsum(body_h)); hts <- c(head_h, body_h)
  table_rows <- lapply(seq_along(hts), function(i) list(x = edge / tot_w, y = (edge + tops[i]) / H_all, w = width / tot_w, h = hts[i] / H_all))
  invisible(list(file = file, width = tot_w, height = height + 2 * edge, table_rows = table_rows))
}

if (sys.nframe() == 0) {
  deck_font()
  df <- data.frame(Characteristic = c("Age, median (IQR)", "Sex", "Women", "Men", "Lived alone"),
                   Exercise = c("81 (75–86)", "", "88 (73%)", "32 (27%)", "41 (34%)"), Usual = c("82 (76–87)", "", "85 (72%)", "33 (28%)", "45 (38%)"), check.names = FALSE)
  names(df) <- c("Characteristic", "Home exercise (n = 120)", "Usual care (n = 118)")
  paper_table_png(df, file.path(Sys.getenv("TMPDIR", tempdir()), "demo_table.png"), width = 7.2, indent = c(0, 0, 1, 1, 0), bold = 2)
}
