# Render the synthetic walkthrough from a scratch working directory.
#   Rscript example_figures.R [input-dir]
# The input directory defaults to examples/recovery. When it holds pain.csv (the update scenario), the overview,
# Discussion and summary gain a pain-score row and the pain-score Methods and Results exhibits are drawn; every other
# exhibit is drawn exactly as in the first deck.
script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
templates <- dirname(normalizePath(script))
source(file.path(templates, "table_grob.R"))
source(file.path(templates, "concept_diagram.R"))
source(file.path(templates, "status_badge.R"))
input <- commandArgs(trailingOnly = TRUE)
example <- if (length(input)) input[1] else file.path(templates, "..", "examples", "recovery")
pain <- if (file.exists(file.path(example, "pain.csv"))) read.csv(file.path(example, "pain.csv")) else NULL
counts <- read.csv(file.path(example, "counts.csv"))
arms <- c("Exercises", "Usual care")
primary_week <- 4
at_visit <- function(week) {
  visit <- counts[counts$week == week, ]
  visit[match(arms, visit$arm), ]
}
baseline <- at_visit(0)
last <- at_visit(primary_week)

background <- data.frame(
  Evidence = c("Earlier trial", "Fictional pilot"),
  Comparison = c("Add supervised physiotherapy to usual care", "Add supervised exercises to usual care"),
  Endpoint = c("Overall functional recovery", "Pain-free walking"),
  "Evidence to date" = c("No clinically important benefit shown", "Walking benefit remains the question"),
  check.names = FALSE
)
table_png(background, "img/background.png", base_size = 15)

overview <- data.frame(
  id = c("sprain", "exercise", "usual", "assess", "test", "report"),
  label = c("Adults with\nankle sprain", "Usual care +\nsupervised exercises", "Usual care alone",
            "Walking recovery", "Pain-free walk\nat week 4", "Usual walking\nThreshold open"),
  x = c(0.125, 0.375, 0.375, 0.625, 0.875, 0.875), y = c(0.5, 0.76, 0.24, 0.5, 0.76, 0.24),
  colour = c("#595959", "#D55E00", "#0072B2", "#595959", "#595959", "#595959"),
  status = c(NA, NA, NA, NA, "Inconclusive", "Design open")   # the shared estimate states, with a key
)
routes <- data.frame(from = c("sprain", "sprain", "exercise", "usual", "assess", "assess"),
                     to = c("exercise", "usual", "assess", "assess", "test", "report"))
node_height <- 0.27
if (!is.null(pain)) {
  # The update adds a third outcome between the two walking outcomes.
  overview$y <- c(0.525, 0.78, 0.27, 0.525, 0.83, 0.22)
  overview$label[overview$id == "assess"] <- "Week 4 assessment"
  overview <- rbind(overview, data.frame(id = "pain", label = "Pain score\nat week 4", x = 0.875, y = 0.525,
                                         colour = "#595959", status = "Inconclusive"))
  routes <- rbind(routes, data.frame(from = "assess", to = "pain"))
  node_height <- 0.2
}
concept_diagram(overview, routes, "img/overview.png", node_width = 0.22, node_height = node_height,
                width = 12, point_size = 17)

flow <- sprintf("%d allocated\n%d assessed at week %d", baseline$participants, last$participants, primary_week)
design <- data.frame(
  id = c("allocate", "exercise", "usual", "assess", "contrast"),
  label = c("Week 0: enroll and\nrandomize equally", paste0("Usual care +\nsupervised exercises\n", flow[1]),
            paste0("Usual care alone\n", flow[2]), "Week 4 outcome\nWalk 10 min without\nankle pain",
            "Risk difference\nAdded exercises\nminus usual care"),
  x = c(0.12, 0.37, 0.37, 0.62, 0.87), y = c(0.54, 0.77, 0.25, 0.54, 0.54),
  colour = c("#595959", "#D55E00", "#0072B2", "#595959", "#595959")
)
visits <- data.frame(from = c("allocate", "allocate", "exercise", "usual", "assess"),
                     to = c("exercise", "usual", "assess", "assess", "contrast"))
concept_diagram(design, visits, "img/design.png", node_width = 0.22,
                node_height = 0.35, width = 12, height = 4.5, point_size = 17)

group_size <- unique(counts$participants)
stopifnot(length(group_size) == 1)
dir.create("img/aligned", recursive = TRUE, showWarnings = FALSE)
for (arm in arms) {
  data <- counts[counts$arm == arm, ]
  file <- if (arm == "Exercises") "exercises.png" else "usual-care.png"
  colour <- if (arm == "Exercises") "#D55E00" else "#0072B2"
  ragg::agg_png(file.path("img/aligned", file), width = 5.8, height = 4.05,
                units = "in", res = 220, background = "white")
  par(mar = c(3.8, 4.5, 2.5, 1.0), family = "Arial")
  plot(data$week, data$recovered, type = "l", xlim = range(counts$week),
       ylim = c(0, group_size), xaxs = "i", yaxs = "i", xlab = "Week since enrollment",
       ylab = paste0("Passed this visit (out of ", group_size, ")"), yaxt = "n", col = colour, lwd = 2, las = 1)
  mtext("Pass: 10 min walking without ankle pain", side = 3, line = 0.55, adj = 0)
  axis(2, at = seq(0, group_size, length.out = 5), las = 1)
  points(data$week, data$recovered, col = colour, pch = 16, xpd = TRUE)
  ticks <- axTicks(1)
  dev.off()
  # base graphics leave no grob tree, so list the drawn strings (axis ticks included) for the deck check
  drawn_text(file.path("img/aligned", file), c("Week since enrollment", paste0("Passed this visit (out of ", group_size, ")"),
             "Pass: 10 min walking without ankle pain", ticks,
             seq(0, group_size, length.out = 5)))
}

risk <- last$recovered / last$participants
difference <- risk[1] - risk[2]
interval <- difference + c(-1, 1) * qnorm(0.975) * sqrt(sum(risk * (1 - risk) / last$participants))
primary <- data.frame(
  "Week 4 outcome" = "Walk 10 min without ankle pain",
  "Usual care + exercises" = sprintf("%d/%d", last$recovered[1], last$participants[1]),
  "Usual care alone" = sprintf("%d/%d", last$recovered[2], last$participants[2]),
  "Risk difference in percentage points\nAdded exercises minus usual care\nEstimate (95% confidence interval)" =
    sprintf("%+.0f (%+.0f to %+.0f)", 100 * difference, 100 * interval[1], 100 * interval[2]),
  check.names = FALSE
)
table_png(primary, "img/primary_result.png", base_size = 17, notes = "Fictional pilot.")

comparison <- "Adults with ankle sprain\nCare + supervised exercises\nvs usual care alone"
found <- data.frame(
  Outcome = "Walk 10 min without\nankle pain at week 4",
  Compared = comparison,
  Result = sprintf("%+.0f percentage points\n95%% CI %+.0f to %+.0f", 100 * difference, 100 * interval[1], 100 * interval[2]),
  Status = "Inconclusive"
)
unmeasured <- data.frame(
  Outcome = "Usual walking\nSelf-report proposed",
  Compared = comparison,
  Result = "Threshold and follow-up\nnot yet chosen",
  Status = "Design open"
)
table_png(unmeasured, "img/usual_walking.png", base_size = 17, notes = "Synthetic protocol v1.")
summary_unmeasured <- unmeasured

if (!is.null(pain)) {
  # New analysis in the update: mean week-4 pain score, exercises minus usual care, with a Welch-type interval.
  pain <- pain[match(arms, pain$arm), ]
  pain_difference <- pain$mean[1] - pain$mean[2]
  pain_interval <- pain_difference + c(-1, 1) * qnorm(0.975) * sqrt(sum(pain$sd^2 / pain$participants))
  pain_method <- data.frame(
    Outcome = "Pain score at week 4",
    Measure = "0 = no pain, 10 = worst pain\nSelf-reported at the visit",
    Compared = "Same randomized arms\nas the walking test",
    Difference = "Mean score with added\nexercises minus usual care",
    check.names = FALSE
  )
  table_png(pain_method, "img/pain_method.png", base_size = 17, notes = "Synthetic protocol v2.")
  pain_result <- data.frame(
    "Week 4 outcome" = "Pain score, 0 to 10",
    "Usual care + exercises" = sprintf("%.1f (SD %.1f)\nn = %d", pain$mean[1], pain$sd[1], pain$participants[1]),
    "Usual care alone" = sprintf("%.1f (SD %.1f)\nn = %d", pain$mean[2], pain$sd[2], pain$participants[2]),
    "Mean difference in points\nAdded exercises minus usual care\nEstimate (95% confidence interval)" =
      sprintf("%+.1f (%+.1f to %+.1f)", pain_difference, pain_interval[1], pain_interval[2]),
    check.names = FALSE
  )
  table_png(pain_result, "img/pain_result.png", base_size = 17, notes = "Fictional pilot.")
  # A third summary row: the comparison cell shortens to two lines so the table keeps 14 pt in its slot.
  found$Compared <- summary_unmeasured$Compared <- "Adults with ankle sprain\nAdded exercises vs usual care"
  found <- rbind(found, data.frame(
    Outcome = "Pain score (0 to 10)\nat week 4",
    Compared = "Same adults and groups",
    Result = sprintf("%+.1f points\n95%% CI %+.1f to %+.1f", pain_difference, pain_interval[1], pain_interval[2]),
    Status = "Inconclusive"
  ))
}

# Discussion: what each result means for the decision Background names (offering supervised exercise visits) and
# what would change that. The numbers stay on the Results slides and in the summary, so no cell repeats them.
discussion <- data.frame(
  Question = c("Pain-free walk, week 4", "Usual walking"),
  "What it means for offering exercise visits" = c("Fits a benefit and\nno difference", "Not yet informative"),
  "What would change that" = c("A larger trial excluding\nno difference", "A chosen threshold\nand follow-up"),
  check.names = FALSE
)
if (!is.null(pain)) {
  discussion <- rbind(discussion[1, ], data.frame(
    Question = "Pain score, week 4",
    "What it means for offering exercise visits" = "Same, as imprecise",
    "What would change that" = "The same trial",
    check.names = FALSE
  ), discussion[2, ])
}
table_png(discussion, "img/discussion.png", base_size = 16, align = c(0, 0, 0),
          slot = c(12.3, 5.2))   # the source line names the pilot and protocol   # stops below 14 pt in the slot
summary_table_png(found, "img/summary.png", unmeasured = summary_unmeasured, base_size = 15,
                  notes = "Fictional pilot.", slot = c(12.3, 4.6))

denominators <- data.frame(
  Week = counts$week[counts$arm == "Exercises"],
  "Usual care + exercises" = counts$participants[counts$arm == "Exercises"],
  "Usual care alone" = counts$participants[counts$arm == "Usual care"],
  check.names = FALSE
)
table_png(denominators, "img/denominators.png", base_size = 16)
