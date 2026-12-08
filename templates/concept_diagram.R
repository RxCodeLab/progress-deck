# Draw an R fallback from the same node-and-edge brief used for a concept.
# check_connectors() fails a drawing whose arrow does not start and end on its boxes' edges or whose shaft is too
# short to read; concept_diagram() runs it, and a study's own diagram code can call it with its boxes and arrows.
# nodes: id, label, x, y (normalized coordinates), optional colour, optional status
# edges: from, to, optional label
# status: an estimate state per node (references/status.md) or NA, drawn as a badge on the node's top edge with a
# key along the bottom of the canvas; source status_badge.R first. Overview marks use only these words, never
# marks of the deck's own.
# drawn_text.R records the words each exhibit draws (see that file); load it from this file's folder.
local({
  if (exists("drawn_text", mode = "function")) return(invisible())
  sourced <- Filter(Negate(is.null), lapply(sys.frames(), function(frame) frame$ofile))
  script <- grep("^--file=", commandArgs(), value = TRUE)
  here <- if (length(sourced)) dirname(sourced[[length(sourced)]]) else if (length(script)) dirname(sub("^--file=", "", script[1])) else "."
  if (!file.exists(file.path(here, "drawn_text.R"))) stop("source templates/drawn_text.R before this helper")
  sys.source(file.path(here, "drawn_text.R"), envir = globalenv())
})

concept_diagram <- function(nodes, edges, file, node_width = 0.25, node_height = 0.19,
                            width = 10, height = 4.5, family = "Arial", point_size = 18) {
  stopifnot(all(c("id", "label", "x", "y") %in% names(nodes)),
            all(c("from", "to") %in% names(edges)), !anyDuplicated(nodes$id),
            is.numeric(nodes$x), is.numeric(nodes$y),
            all(nodes$x >= node_width / 2 & nodes$x <= 1 - node_width / 2),
            all(nodes$y >= node_height / 2 & nodes$y <= 1 - node_height / 2))
  from <- match(edges$from, nodes$id)
  to <- match(edges$to, nodes$id)
  if (anyNA(from) || anyNA(to) || any(from == to)) stop("Every edge must join two named nodes.")
  marked <- if ("status" %in% names(nodes)) !is.na(nodes$status) & nodes$status != "" else rep(FALSE, nrow(nodes))
  if (any(marked)) {
    if (!exists("status_badge_grob")) stop("source templates/status_badge.R before drawing status marks")
    invisible(status_style(nodes$status[marked]))
    if (any(nodes$y - node_height / 2 < 0.1)) stop("leave the bottom tenth of the canvas for the status key")
  }
  dx <- nodes$x[to] - nodes$x[from]
  dy <- nodes$y[to] - nodes$y[from]
  offset <- pmin(node_width / (2 * abs(dx)), node_height / (2 * abs(dy)))
  if (any(offset >= 0.5)) stop("Connected nodes must leave room for arrowheads.")
  outlines <- if ("colour" %in% names(nodes)) nodes$colour else "#595959"
  inch <- function(v, size) v * size
  boxes <- data.frame(id = nodes$id, x0 = inch(nodes$x - node_width / 2, width), x1 = inch(nodes$x + node_width / 2, width),
                      y0 = inch(nodes$y - node_height / 2, height), y1 = inch(nodes$y + node_height / 2, height))
  check_connectors(boxes, data.frame(from = edges$from, to = edges$to,
                                     x = inch(nodes$x[from] + offset * dx, width), y = inch(nodes$y[from] + offset * dy, height),
                                     xend = inch(nodes$x[to] - offset * dx, width), yend = inch(nodes$y[to] - offset * dy, height)))

  dir.create(dirname(file), recursive = TRUE, showWarnings = FALSE)
  ragg::agg_png(file, width = width, height = height, units = "in", res = 220, background = "white")
  on.exit(grDevices::dev.off())
  grid::grid.newpage()
  for (i in seq_along(from)) {
    grid::grid.segments(nodes$x[from[i]] + offset[i] * dx[i], nodes$y[from[i]] + offset[i] * dy[i],
                        nodes$x[to[i]] - offset[i] * dx[i], nodes$y[to[i]] - offset[i] * dy[i],
                        arrow = grid::arrow(length = grid::unit(2.5, "mm"), type = "closed"),
                        gp = grid::gpar(col = "#595959", fill = "#595959", lwd = 2))
  }
  grid::grid.rect(nodes$x, nodes$y, width = node_width, height = node_height,
                  gp = grid::gpar(fill = "white", col = outlines, lwd = 2))
  grid::grid.text(nodes$label, nodes$x, nodes$y,
                  gp = grid::gpar(fontfamily = family, fontsize = point_size, col = "black"))
  for (i in which(marked)) {
    grid::grid.draw(status_badge_grob(nodes$status[i], nodes$x[i] + node_width / 2 - 0.01, nodes$y[i] + node_height / 2,
                                      fontsize = point_size - 6, family = family, just = "right"))
  }
  if (any(marked)) grid::grid.draw(status_key_grob(STATUS_STYLES$status[STATUS_STYLES$status %in% nodes$status[marked]],
                                                   0.01, 0.045, fontsize = point_size - 6, family = family))
  if ("label" %in% names(edges)) {
    grid::grid.text(edges$label, (nodes$x[from] + nodes$x[to]) / 2,
                    (nodes$y[from] + nodes$y[to]) / 2 + 0.055,
                    gp = grid::gpar(fontfamily = family, fontsize = point_size - 4, col = "#595959"))
  }
  strings <- grob_strings(grid::grid.grab())
  on.exit(drawn_text(file, strings), add = TRUE, after = TRUE)   # after the device closes
  invisible(file)
}

# boxes: id, x0, x1, y0, y1; arrows: from, to, x, y, xend, yend; all in inches on the drawn canvas.
# Each arrow must start on an edge of its from box and end on an edge of its to box (within tol), and keep a
# visible shaft of at least min_shaft beyond an arrowhead of head inches.
check_connectors <- function(boxes, arrows, tol = 0.02, head = 0.1, min_shaft = 0.12) {
  on_edge <- function(b, x, y) {
    inside <- x >= b$x0 - tol & x <= b$x1 + tol & y >= b$y0 - tol & y <= b$y1 + tol
    inside & pmin(abs(x - b$x0), abs(x - b$x1), abs(y - b$y0), abs(y - b$y1)) <= tol
  }
  problems <- character(0)
  for (i in seq_len(nrow(arrows))) {
    a <- arrows[i, ]
    f <- boxes[boxes$id == a$from, ]; t <- boxes[boxes$id == a$to, ]
    if (nrow(f) != 1 || nrow(t) != 1) { problems <- c(problems, sprintf("%s -> %s: unknown box", a$from, a$to)); next }
    if (!on_edge(f, a$x, a$y)) problems <- c(problems, sprintf("%s -> %s: starts off the edge of %s", a$from, a$to, a$from))
    if (!on_edge(t, a$xend, a$yend)) problems <- c(problems, sprintf("%s -> %s: ends off the edge of %s", a$from, a$to, a$to))
    shaft <- sqrt((a$xend - a$x)^2 + (a$yend - a$y)^2) - head
    if (shaft < min_shaft) problems <- c(problems, sprintf("%s -> %s: shaft %.2f in, under %.2f in", a$from, a$to, shaft, min_shaft))
  }
  if (length(problems)) stop("connector check failed:\n  ", paste(problems, collapse = "\n  "))
  invisible(TRUE)
}

# Step boxes for D.revealSteps, as fractions of the drawn canvas, written beside the PNG as <name>.steps.json.
# boxes: x0, x1, y0, y1 in inches from the canvas's bottom-left corner, one row per step in click order; width and
# height: the canvas size in inches. Draw each step as a band that crosses no text.
#   D.revealSteps(s, JSON.parse(fs.readFileSync('img/flow.steps.json', 'utf8')).map(b => ({ of: 0, ...b })))
reveal_steps_json <- function(png, boxes, width, height) {
  stopifnot(all(c("x0", "x1", "y0", "y1") %in% names(boxes)), nrow(boxes) >= 2,
            all(boxes$x0 >= 0 & boxes$x1 <= width & boxes$y0 >= 0 & boxes$y1 <= height & boxes$x1 > boxes$x0 & boxes$y1 > boxes$y0))
  steps <- sprintf('{"x": %.4f, "y": %.4f, "w": %.4f, "h": %.4f}', boxes$x0 / width, 1 - boxes$y1 / height,
                   (boxes$x1 - boxes$x0) / width, (boxes$y1 - boxes$y0) / height)
  if (!grepl("\\.png$", png, ignore.case = TRUE)) stop("reveal_steps_json needs the .png file name: ", png)
  out <- paste0(tools::file_path_sans_ext(png), ".steps.json")
  writeLines(paste0("[\n  ", paste(steps, collapse = ",\n  "), "\n]"), out)
  invisible(out)
}
