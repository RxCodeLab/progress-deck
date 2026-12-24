# Tests for the R templates. Run from the repo root:  scripts/deck.sh test-templates
here <- normalizePath(file.path(dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])), "..", "templates"))
suppressMessages(for (f in c("paper_theme.R", "paper_table.R", "forest_table.R", "cum_incidence.R")) source(file.path(here, f)))
ok <- TRUE
check <- function(label, cond) { cat(if (cond) "PASS  " else "FAIL  ", label, "\n", sep = ""); if (!cond) ok <<- FALSE }
tmp <- tempfile(fileext = ".png")
fails <- function(expr) inherits(try(force(expr), silent = TRUE), "try-error")
table_data <- data.frame(Measure = "Count", Value = 5L)
check("presentation tables reject manuscript notes", fails(paper_table_png(table_data, tmp, notes = "Manuscript-only note")))
check("manuscript output can retain the note", !fails(paper_table_png(table_data, tmp, notes = "Manuscript-only note", manuscript = TRUE)))
forest_data <- data.frame(label = "Mean score", est = 0, lo = -1, hi = 1)
check("forest plots need an explicit measure and reference", fails(forest_table_png(forest_data, tmp)))
check("a linear contrast with a zero reference draws", !fails(
  forest_table_png(forest_data, tmp, ref = 0, log = FALSE, axis_label = "Score difference (points)")
))
quit(status = if (ok) 0 else 1)
