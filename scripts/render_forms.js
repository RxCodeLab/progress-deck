// Build one slide per form with the same kit used for assembly.
const path = require('node:path');
const { newDeck } = require('deck_kit_next');

async function build() {
  const [run, file] = process.argv.slice(2);
  const { options, candidates } = require(path.resolve(file));
  if (!Array.isArray(candidates) || candidates.length < 1 || candidates.length > 3) {
    throw new Error('Export one to three form candidates (one only for a revision of the chosen form or a kept form)');
  }
  if (new Set(candidates.map(candidate => candidate.id)).size !== candidates.length) {
    throw new Error('Form candidate IDs must be unique');
  }
  const deck = newDeck({ ...options, out: path.join(run, 'candidates.pptx') });
  for (const [index, candidate] of candidates.entries()) {
    if (typeof candidate.id !== 'string' || !candidate.id.trim() || typeof candidate.draw !== 'function') {
      throw new Error('Each candidate needs an ID and a draw callback');
    }
    const id = `candidate-${index + 1}`;
    await candidate.draw(deck, { id });
    if (deck.pptx.slides.length !== index + 1 || deck.pptx.slides[index]._name !== id) {
      throw new Error(`${candidate.id} must draw one slide using the supplied slide ID`);
    }
  }
  await deck.save();
}

build().catch(error => { console.error(error.message); process.exitCode = 1; });
