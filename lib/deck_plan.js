// The same predicates populate the plan and reviewer prompts and gate the kit.
const PARTS = {
  generatedOverview: [() => true, 'Plan a paperbanana_sub overview for each main study.', 'Check that the overview draws the verified study process.'],
  workStates: [p => !!p.unfinished, 'Plan the applicable work states.', 'Check each displayed work state against current records.'],
  codeLists: [p => p.hasCodeLists === true && p.codeListsSupplementaryOnly !== true, 'Plan the code-list table.', 'Check the table against the study code lists.'],
  ownerDecision: [p => p.kind === 'progress' && !!p.ownerDecision, 'Plan the owner decision.', 'Check that the choice and evidence for its options are clear.'],
  downstreamUse: [p => !!p.downstreamUse, 'Plan the reported use of the method.', 'Check that the downstream use follows the method and is reported by the paper.'],
  cohortTemplates: [p => p.cohort === true && p.newAnalysis === true, 'Select any applicable cohort template.', 'Check its measures, units and reference against the analysis.'],
};

const FIELDS = [
  'Stable slide ID', 'Headline', 'Viewer task', 'Evidence and crop', 'Content items and delivery in outline.json',
];

function triggeredParts(plan) {
  const active = Object.entries(PARTS).filter(([, [applies]]) => applies(plan));
  return {
    planTemplate: () => [
      '# Slide plan', '', '- Audience and assumed knowledge', '- Talk time available', '',
      ...FIELDS.map(field => `- ${field}`), '',
      ...active.map(([, [, prompt]]) => `- ${prompt}`),
      ...(plan.hasCodeLists && plan.codeListsSupplementaryOnly ? ['- Put spoken code-list coverage in the speaker notes.'] : []),
    ].join('\n'),
    enabled: part => {
      if (!Object.hasOwn(PARTS, part)) throw new Error(`Unknown plan part: ${part}`);
      return active.some(([key]) => key === part);
    },
    planPrompts: () => Object.fromEntries(active.map(([key, [, prompt]]) => [key, prompt])),
    reviewChecklist: () => Object.fromEntries(active.map(([key, [, , check]]) => [key, check])),
  };
}

module.exports = { triggeredParts };

if (require.main === module) {
  const fs = require('node:fs');
  const [file] = process.argv.slice(2);
  const plan = triggeredParts(JSON.parse(fs.readFileSync(file, 'utf8')));
  process.stdout.write(JSON.stringify({ template: plan.planTemplate(), review: plan.reviewChecklist() }, null, 2) + '\n');
}
