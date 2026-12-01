/* Candidate ranking, partial exports, and independent saved-layout snapshots. */
(function (root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.HexLayoutCollection = api;
})(typeof globalThis !== 'undefined' ? globalThis : self, function () {
  'use strict';
  // The five score terms. Lower is better for each. Distance to the transformed centre stays in
  // result.metrics as a diagnostic and is not scored.
  //
  // Every term is put on a scale that does not depend on the other layouts: 0 is ideal and 1 is
  // about what a random assignment gives. Four terms are divided by a reference value of the map
  // (result.scoreReference, set in jobs.js). Roughness is the outline's excess over a circle as a
  // share of the circle; the score takes it as a share of the outline, which stays below 1.
  const ratio = (value, reference) => reference > 0 ? value / reference : 0;
  const TERMS = [
    {key: 'originalMovement', label: 'Original movement', value: result => result.diagnostics?.originalDisplacementMean, scaled: ratio},
    {key: 'adjacency', label: 'Adjacency', value: result => result.metrics?.adjacency, scaled: ratio},
    {key: 'angle', label: 'Orientation', value: result => result.metrics?.angle, scaled: ratio},
    {key: 'roughness', label: 'Roughness', value: result => result.metrics?.roughness, scaled: value => value / (1 + value)},
    {key: 'statesSplit', label: 'States split', value: result => result.stateMetrics?.statesSplit?.length, scaled: ratio}
  ];
  const REFERENCED = TERMS.filter(term => term.scaled === ratio).map(term => term.key);
  const clone = value => typeof structuredClone === 'function'
    ? structuredClone(value) : JSON.parse(JSON.stringify(value));
  const invalid = () => { throw new Error('Ranking requires finite, nonnegative weights and metrics.'); };

  function termValues(result) {
    const values = {};
    for (const term of TERMS) {
      const value = term.value(result);
      if (!Number.isFinite(value) || value < 0) invalid();
      values[term.key] = value;
    }
    return values;
  }

  // What each term is divided by. A reference of 0 means the term cannot rise above 0 on this map,
  // for example States split when no state has two regions.
  function referenceValues(result) {
    const reference = result.scoreReference;
    for (const key of REFERENCED) {
      if (!reference || !Number.isFinite(reference[key]) || reference[key] < 0) throw new Error('Scoring requires the reference values of the map.');
    }
    return reference;
  }

  // Every term on its fixed scale. A layout's values are the same whichever other layouts it is
  // ranked with.
  function scaledValues(result) {
    const values = termValues(result), reference = referenceValues(result), output = {};
    for (const term of TERMS) output[term.key] = term.scaled(values[term.key], reference[term.key]);
    return output;
  }

  // Weighted mean of the scaled terms.
  function score(result, weights = {}) {
    const values = scaledValues(result);
    let total = 0, weightSum = 0;
    for (const term of TERMS) {
      const weight = weights[term.key] ?? 1;
      if (!Number.isFinite(weight) || weight < 0) invalid();
      total += weight * values[term.key];
      weightSum += weight;
    }
    const output = weightSum > 0 ? total / weightSum : 0;
    if (!Number.isFinite(output)) throw new Error('The weighted score exceeds the supported range.');
    return output;
  }

  function compareIds(a, b) {
    const left = String(a ?? ''), right = String(b ?? '');
    if (/^\d+$/.test(left) && /^\d+$/.test(right)) {
      const delta = Number(left) - Number(right);
      if (Number.isFinite(delta) && delta) return delta;
    }
    return left < right ? -1 : left > right ? 1 : 0;
  }

  function rank(results, weights = {}) {
    return results.map((result, order) => ({result, order, score: score(result, weights)}))
      .sort((a, b) => a.score - b.score ||
        ((Number.isFinite(a.result.index) ? a.result.index : Number.MAX_SAFE_INTEGER) -
         (Number.isFinite(b.result.index) ? b.result.index : Number.MAX_SAFE_INTEGER)) ||
        compareIds(a.result.id, b.result.id) || a.order - b.order)
      .map(entry => entry.result);
  }

  function selectedInRankOrder(results, weights, selectedIds) {
    const selected = new Set(Array.from(selectedIds || [], id => String(id)));
    return rank(results, weights).filter(result => selected.has(String(result.id)));
  }

  function token(value, label) {
    const text = String(value);
    if (!/^[A-Za-z0-9_]{1,24}$/.test(text)) {
      throw new Error(`${label} must be a short alphanumeric identifier.`);
    }
    return text;
  }

  function keyFor(result, batchId) {
    const mode = result.mode || 'generated';
    if (!['generated', 'nyu-fixed'].includes(mode)) throw new Error('Only candidate layouts can be saved.');
    return `${token(batchId, 'Batch ID')}-${mode}-${token(result.id, 'Candidate ID')}`;
  }

  // Saved layouts keep their scores, whichever batches they came from.
  function rankedEntries(entries, weights) {
    // For identical saved scores, preserve the order in which layouts were saved.
    return entries.map((entry, order) => ({entry, order, score: score(entry.result, weights)}))
      .sort((a, b) => a.score - b.score || a.order - b.order)
      .map(item => item.entry);
  }

  function create() {
    const entries = new Map();
    return {
      get size() { return entries.size; },
      add(result, batchId) {
        const key = keyFor(result, batchId);
        if (entries.has(key)) return entries.get(key);
        if (entries.size >= 512) throw new Error('Saved layouts are limited to 512. Remove a layout before adding another.');
        scaledValues(result);
        const entry = {key, batchId, originalId: result.id, result: clone(result)};
        entries.set(key, entry);
        return entry;
      },
      has(result, batchId) { return entries.has(keyFor(result, batchId)); },
      get(key) { return entries.get(key); },
      remove(key) { return entries.delete(key); },
      list(weights = {}) { return rankedEntries([...entries.values()], weights); }
    };
  }

  function exportCandidates(entries, weights = {}) {
    return rankedEntries(entries, weights).map((entry, index) => ({
      ...clone(entry.result),
      id: entry.key,
      rank: index + 1,
      score: score(entry.result, weights),
      sourceCandidateId: entry.originalId,
      sourceBatchId: entry.batchId
    }));
  }

  const terms = TERMS.map(term => ({key: term.key, label: term.label}));
  return {terms, termValues, referenceValues, scaledValues, score, rank, selectedInRankOrder, create, exportCandidates};
});
