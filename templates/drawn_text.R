# Record the words an exhibit draws, beside its PNG as <file>.text.json, so the deck check can scan text inside
# images for working labels and count it toward the slide's word total without reading pixels. The skill's R helpers
# (table_png, concept_diagram, design_diagram, cum_incidence_png) write it themselves; for your own exhibit, call
#   drawn_text("img/fig.png", grob_strings(ggplotGrob(p)))       # a ggplot, after saving the PNG
#   drawn_text("img/fig.png", c("Week since enrollment", ...))  # base graphics: list the strings you drew
# The record carries the PNG's MD5, so a PNG redrawn without its record is not matched to stale text.

# Every string in a grid grob tree: text grobs, titles, table cells, tick labels.
grob_strings <- function(g) {
  out <- character(0)
  walk <- function(x) {
    if (is.null(x)) return()
    if (inherits(x, "text") && !is.null(x$label)) out <<- c(out, as.character(x$label))
    if (!is.null(x$children)) for (child in x$children) walk(child)
    if (!is.null(x$grobs)) for (child in x$grobs) walk(child)
  }
  walk(g)
  out[!is.na(out) & nzchar(trimws(out))]
}

drawn_text <- function(file, strings, rows = NULL) {   # rows: a table's body rows, for its word guide
  if (!file.exists(file)) stop("drawn_text: draw and close ", file, " first")
  strings <- as.character(unlist(strings))
  strings <- strings[!is.na(strings) & nzchar(trimws(strings))]
  esc <- function(s) {
    s <- gsub("\\", "\\\\", s, fixed = TRUE)
    s <- gsub("\"", "\\\"", s, fixed = TRUE)
    s <- gsub("\n", "\\n", s, fixed = TRUE)
    s <- gsub("\t", "\\t", s, fixed = TRUE)
    paste0("\"", gsub("[[:cntrl:]]", " ", s), "\"")
  }
  body <- sprintf("{\"png\": %s, \"md5\": \"%s\", %s\"strings\": [%s]}", esc(basename(file)),
                  unname(tools::md5sum(file)), if (is.null(rows)) "" else sprintf("\"rows\": %d, ", as.integer(rows)),
                  paste(vapply(strings, esc, ""), collapse = ", "))
  con <- file(paste0(file, ".text.json"), open = "w", encoding = "UTF-8")
  on.exit(close(con))
  writeLines(body, con)
  invisible(strings)
}
