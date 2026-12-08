# Status badges for R exhibits: one fixed style per estimate state (references/status.md), the same as STATUS in
# lib/deck_lib.js, so a mark in an overview, a summary table and a native slide badge read alike. The word is always
# printed; the style only repeats it. A figure that marks states shows a key with status_key_grob().
#   source("status_badge.R")
#   grid::grid.draw(status_badge_grob("Preliminary", x = 0.8, y = 0.9))
#   grid::grid.draw(status_key_grob(c("Finding", "Preliminary", "Planned"), x = 0.02, y = 0.04))
STATUS_STYLES <- data.frame(
  status = c("Finding", "Inconclusive", "Preliminary", "Not estimable", "Pending", "Planned", "Design open"),
  fill = c("#000000", "#595959", "#FFFFFF", "#F2F2F2", "#D9D9D9", "#FFFFFF", "#FFFFFF"),
  line = c("#000000", "#595959", "#000000", "#595959", "#D9D9D9", "#595959", "#000000"),
  text = c("#FFFFFF", "#FFFFFF", "#000000", "#595959", "#000000", "#595959", "#000000"),
  dash = c(FALSE, FALSE, FALSE, FALSE, FALSE, TRUE, TRUE),
  stringsAsFactors = FALSE)

status_style <- function(status) {
  i <- match(status, STATUS_STYLES$status)
  if (anyNA(i)) stop("status must be one of ", paste(STATUS_STYLES$status, collapse = ", "), ": ",
                     paste(status[is.na(i)], collapse = ", "))
  STATUS_STYLES[i, ]
}

# One badge at x, y (npc by default, or any grid unit), centred or with just = "left" or "right"; its width follows
# the word. Positions are resolved in inches on the open device, so call it while the figure's device is open.
status_badge_grob <- function(status, x, y, fontsize = 12, family = "Arial", default.units = "npc", just = "centre") {
  st <- status_style(status)
  inch_x <- function(v) grid::convertX(if (grid::is.unit(v)) v else grid::unit(v, default.units), "in", valueOnly = TRUE)
  inch_y <- function(v) grid::convertY(if (grid::is.unit(v)) v else grid::unit(v, default.units), "in", valueOnly = TRUE)
  w <- badge_width(status, fontsize, family); h <- fontsize * 1.6 / 72
  x0 <- inch_x(x) - switch(just, left = 0, right = w, w / 2); y0 <- inch_y(y)
  grid::gTree(children = grid::gList(
    grid::roundrectGrob(grid::unit(x0, "in"), grid::unit(y0, "in"), width = grid::unit(w, "in"), height = grid::unit(h, "in"),
                        just = "left", r = grid::unit(0.2, "snpc"),
                        gp = grid::gpar(fill = st$fill, col = st$line, lwd = 1.2, lty = if (st$dash) "22" else "solid")),
    grid::textGrob(status, x = grid::unit(x0 + w / 2, "in"), y = grid::unit(y0, "in"),
                   gp = grid::gpar(fontfamily = family, fontsize = fontsize, fontface = "bold", col = st$text))),
    name = paste0("status-", gsub(" ", "-", tolower(status))))
}

badge_width <- function(status, fontsize = 12, family = "Arial") {
  grid::convertWidth(grid::grobWidth(grid::textGrob(status, gp = grid::gpar(fontfamily = family, fontsize = fontsize,
    fontface = "bold"))), "in", valueOnly = TRUE) + fontsize * 0.9 / 72
}

# A key: a grey title, then the states in use, left to right from x, y (left-centre of the title).
status_key_grob <- function(statuses, x, y, fontsize = 12, family = "Arial", default.units = "npc",
                            title = "Estimate status") {
  statuses <- unique(statuses)
  x <- grid::convertX(if (grid::is.unit(x)) x else grid::unit(x, default.units), "in", valueOnly = TRUE)
  y <- if (grid::is.unit(y)) y else grid::unit(y, default.units)
  lead <- grid::textGrob(title, x = grid::unit(x, "in"), y = y, hjust = 0,
                         gp = grid::gpar(fontfamily = family, fontsize = fontsize, col = "#595959"))
  kids <- list(lead)
  at <- x + grid::convertWidth(grid::grobWidth(lead), "in", valueOnly = TRUE) + fontsize * 0.8 / 72
  for (s in statuses) {
    kids[[length(kids) + 1]] <- status_badge_grob(s, grid::unit(at, "in"), y, fontsize, family, just = "left")
    at <- at + badge_width(s, fontsize, family) + fontsize * 0.8 / 72
  }
  grid::gTree(children = do.call(grid::gList, kids), name = "status-key")
}
