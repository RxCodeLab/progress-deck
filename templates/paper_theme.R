# Shared by the paper-exhibit templates (ggplot2 + ragg). Figures are drawn at the size they are placed on the slide
# (inches, 300 dpi), so their text keeps the point size it was drawn with. Source this file, then the template.
#   source("paper_theme.R"); deck_font()                  # reports which font was found
#   export_png(plot, "img/fig.png", width = 7.2, height = 3.6)
# Font: Calibri if R finds it, else Carlito (metric-compatible), else Arial. Set DECK_FONT_DIR to a folder holding
# Carlito-*.ttf or Calibri*.ttf files to register them from there.
suppressPackageStartupMessages({ library(ggplot2); library(ragg) })

# Paper figures have their own palette and type sizes. Use the same series colours across related exhibits.
deck_col <- list(ink = "#1A2B3C", teal = "#1C7293", red = "#C23B30", body = "#333F4A", grey = "#5F6B77", grey_line = "#77838F",
                 rule = "#D6DEE5", pale = "#F0F4F7", teal_bg = "#E3EEF3", red_bg = "#F9E9E6", arrow = "#9AA8B4")
deck_size <- list(body = 11, small = 10.5, head = 12)   # figure points

.deck_env <- new.env()

deck_font <- function(quiet = FALSE) {
  if (!is.null(.deck_env$family)) return(.deck_env$family)
  dir <- Sys.getenv("DECK_FONT_DIR", "")
  have0 <- c(systemfonts::system_fonts()$family, systemfonts::registry_fonts()$family)
  if (!nzchar(dir) && !any(c("Calibri", "Carlito") %in% have0)) {   # look for LibreOffice's Carlito in the usual places
    cand <- c("/Applications/LibreOffice.app/Contents/Resources/fonts/truetype", "/usr/share/fonts", Sys.glob("/opt/libreoffice*/share/fonts/truetype"))
    for (d in cand) if (dir.exists(d) && length(list.files(d, pattern = "^Carlito.*\\.ttf$", recursive = TRUE, ignore.case = TRUE))) {
      sub <- unique(dirname(list.files(d, pattern = "^Carlito-Regular\\.ttf$", recursive = TRUE, full.names = TRUE, ignore.case = TRUE)))
      dir <- if (length(sub)) sub[1] else d; break
    }
  }
  if (nzchar(dir) && dir.exists(dir)) {
    for (fam in c("Calibri", "Carlito")) {
      f <- function(style) { p <- list.files(dir, pattern = paste0("^", fam, "-?", style, "\\.ttf$"), ignore.case = TRUE, full.names = TRUE); if (length(p)) p[1] else NULL }
      reg <- f("Regular"); if (is.null(reg)) reg <- f("")
      if (!is.null(reg)) {
        bold <- f("Bold"); ital <- f("Italic"); bi <- f("BoldItalic")
        systemfonts::register_font(fam, plain = reg, bold = if (is.null(bold)) reg else bold,
                                   italic = if (is.null(ital)) reg else ital, bolditalic = if (is.null(bi)) reg else bi)
        break
      }
    }
  }
  have <- unique(systemfonts::system_fonts()$family); have <- c(have, systemfonts::registry_fonts()$family)
  fam <- c("Calibri", "Carlito", "Arial")[c("Calibri", "Carlito", "Arial") %in% have][1]
  if (is.na(fam)) { fam <- "sans"; warning("No Calibri, Carlito or Arial found; set DECK_FONT_DIR. Text widths will differ from the slides.") }
  .deck_env$family <- fam
  message("figure font: ", fam, if (fam == "Arial") "  *** WARNING: ARIAL FALLBACK, TEXT WIDTHS DIFFER FROM THE SLIDES; SET DECK_FONT_DIR OR INSTALL CARLITO ***" else "")
  fam
}

# Width in inches of a string at size pt.
text_in <- function(x, size = deck_size$body, bold = FALSE) systemfonts::string_width(x, family = deck_font(TRUE), weight = if (bold) "bold" else "normal", size = size, res = 72) / 72

# Wrap a string at spaces to at most `width` inches. Explicit line breaks ("\n") are kept: each line is wrapped on its own.
# Stops when one word is wider than the width.
wrap_in <- function(x, width, size = deck_size$body, bold = FALSE) {
  wrap1 <- function(s) {
    lines <- character(); cur <- ""
    for (w in strsplit(s, "[ \t]+")[[1]]) {
      if (!nzchar(w)) next
      nxt <- if (nzchar(cur)) paste(cur, w) else w
      if (nzchar(cur) && text_in(nxt, size, bold) > width) { lines <- c(lines, cur); cur <- w } else cur <- nxt
      if (text_in(w, size, bold) > width) stop("'", w, "' is wider than ", round(width, 2), " in at ", size, " pt")
    }
    paste(c(lines, cur), collapse = "\n")
  }
  vapply(x, function(s) paste(vapply(strsplit(s, "\n", fixed = TRUE)[[1]], wrap1, "", USE.NAMES = FALSE), collapse = "\n"), "", USE.NAMES = FALSE)
}
n_lines <- function(x) lengths(regmatches(x, gregexpr("\n", x))) + 1

# ggplot text size argument for a size in pt
pt_size <- function(pt) pt / ggplot2::.pt

paper_theme <- function(base_size = deck_size$body) {
  theme_classic(base_size = base_size, base_family = deck_font(TRUE)) +
    theme(text = element_text(colour = deck_col$ink), axis.text = element_text(colour = deck_col$body, size = base_size),
          axis.title = element_text(colour = deck_col$ink, size = base_size), axis.line = element_line(colour = deck_col$grey_line, linewidth = 0.5),
          axis.ticks = element_line(colour = deck_col$grey_line, linewidth = 0.5), legend.title = element_blank(),
          legend.background = element_blank(), legend.key = element_blank(), legend.text = element_text(size = base_size),
          plot.margin = margin(0, 0, 0, 0), plot.background = element_rect(fill = "white", colour = NA), panel.background = element_rect(fill = "white", colour = NA))
}

# An empty canvas in inch coordinates (origin bottom left of the inner area) for hand-placed exhibits: add annotate()/geom_*()
# layers inside 0..inner_w and 0..inner_h. The picture is inner size plus `pad` on every side (at least 0.16 in between the
# outermost marks and the picture edge); export it with export_canvas().
canvas <- function(inner_w, inner_h, pad = 0.16) {
  ggplot() + scale_x_continuous(limits = c(-pad, inner_w + pad), expand = c(0, 0)) + scale_y_continuous(limits = c(-pad, inner_h + pad), expand = c(0, 0)) +
    coord_cartesian(clip = "off") + theme_void(base_family = deck_font(TRUE)) +
    theme(plot.margin = margin(0, 0, 0, 0), plot.background = element_rect(fill = "white", colour = NA))
}
export_canvas <- function(g, file, inner_w, inner_h, pad = 0.16) export_png(g, file, inner_w + 2 * pad, inner_h + 2 * pad)

# Write a PNG at exactly width x height inches, 300 dpi, no outer padding. `plot` is a ggplot, a grob or a function
# that draws with grid.
export_png <- function(plot, file, width, height, dpi = 300) {
  dir.create(dirname(file), showWarnings = FALSE, recursive = TRUE)
  ragg::agg_png(file, width = width, height = height, units = "in", res = dpi, background = "white")
  on.exit(dev.off())
  if (inherits(plot, "ggplot")) print(plot) else if (is.function(plot)) plot() else grid::grid.draw(plot)
  message("wrote ", file, " (", width, " x ", height, " in, ", width * dpi, " x ", height * dpi, " px)")
  invisible(file)
}
