(function (root) {
  "use strict";
  // A copy of percent_ranks() and priority() in backbone/workers.py (DECISIONS D8, D11).
  // The page cannot run Python, so it carries this copy. tests/test_web_parity.py runs it and the
  // Python on the same industries and fails on any difference in the ranks, the number of numbers
  // used or the score.

  const SIGNALS = ["ai_use_pct", "small_est_share", "share_55_plus", "share_self_employed"];
  const MIN_SIGNALS = 3; // an industry needs this many numbers to get a score
  const LOWER_IS_BETTER = "ai_use_pct";

  // A number is measured when it is a real number. null, a missing key or NaN all mean "not measured".
  function known(value) {
    return typeof value === "number" && !Number.isNaN(value);
  }

  // Each number as a percent rank, 0 to 1, among the industries that have it: how many of the others
  // this one beats, out of the others that have the number. Ties share the lowest rank. A missing number
  // stays missing, and a number that only one industry has is not ranked at all, because one value has
  // nothing to be ranked against.
  function percentRanks(rows) {
    const ranks = rows.map(() => ({}));
    const detail = rows.map(() => ({}));
    for (const s of SIGNALS) {
      const values = rows.map((row) => (known(row[s]) ? row[s] : null));
      const have = values.filter((v) => v !== null).length;
      values.forEach((v, i) => {
        if (v === null || have < 2) {
          ranks[i][s] = null;
          detail[i][s] = null;
          return;
        }
        let beaten = 0;
        for (const w of values) {
          if (w === null) continue;
          if (s === LOWER_IS_BETTER ? w > v : w < v) beaten += 1;
        }
        ranks[i][s] = beaten / (have - 1);
        detail[i][s] = { beaten: beaten, others: have - 1 };
      });
    }
    return { ranks: ranks, detail: detail };
  }

  // numpy rounds halves to the even neighbour, so 62.5 becomes 62 and 63.5 becomes 64.
  function rint(x) {
    const floor = Math.floor(x);
    const rest = x - floor;
    if (rest < 0.5) return floor;
    if (rest > 0.5) return floor + 1;
    return floor % 2 === 0 ? floor : floor + 1;
  }

  // Equal-weight mean of the ranks an industry has, to three decimals. Fewer than MIN_SIGNALS means no score.
  function priority(rows) {
    const ranked = percentRanks(rows);
    return rows.map((_, i) => {
      let sum = 0;
      let used = 0;
      for (const s of SIGNALS) {
        if (ranked.ranks[i][s] !== null) {
          sum += ranked.ranks[i][s];
          used += 1;
        }
      }
      const score = used >= MIN_SIGNALS ? rint((sum / used) * 1000) / 1000 : null;
      return { signals_used: used, priority_score: score, ranks: ranked.ranks[i], detail: ranked.detail[i] };
    });
  }

  // ---- what the page lets a visitor do to the numbers (the page's own, not the build's) ----------------
  //
  //   withhold: { "<industry id>": ["<number>", ...] }   treat these numbers as not measured
  //   fill:     "skip" is what the build does. "zero" turns every missing number into 0 before ranking,
  //             which is the mistake the build avoids (DECISIONS D4).

  function prepare(rows, opts) {
    const withhold = (opts && opts.withhold) || {};
    const fill = (opts && opts.fill) || "skip";
    if (fill !== "skip" && fill !== "zero") throw new Error("fill must be skip or zero");
    return rows.map((row) => {
      const out = {};
      for (const s of SIGNALS) {
        let value = known(row[s]) ? row[s] : null;
        if ((withhold[row.id] || []).includes(s)) value = null;
        if (value === null && fill === "zero") value = 0;
        out[s] = value;
      }
      return out;
    });
  }

  function explore(rows, opts) {
    return priority(prepare(rows, opts)).map((result, i) => Object.assign({ id: rows[i].id }, result));
  }

  // Highest score first, industries without a score last, ties in the order the industries were given.
  function order(results) {
    return results
      .map((result, i) => ({ result: result, i: i }))
      .sort((a, b) => {
        const x = a.result.priority_score;
        const y = b.result.priority_score;
        if (x === null && y === null) return a.i - b.i;
        if (x === null) return 1;
        if (y === null) return -1;
        return y - x || a.i - b.i;
      })
      .map((item) => item.result);
  }

  // Where one industry stands: its place is 1 plus the number of industries with a higher score, so equal
  // scores share a place. place is null when it has no score.
  function standing(results, id) {
    const mine = results.find((result) => result.id === id);
    if (!mine) throw new Error("no industry " + id);
    const scored = results.filter((result) => result.priority_score !== null);
    const place = mine.priority_score === null ? null : 1 + scored.filter((r) => r.priority_score > mine.priority_score).length;
    return { score: mine.priority_score, used: mine.signals_used, place: place, of: scored.length };
  }

  // How many of one industry's four numbers are missing, counting the ones the visitor marked as not measured.
  function missingCount(rows, id, withhold) {
    const i = rows.findIndex((row) => row.id === id);
    if (i < 0) throw new Error("no industry " + id);
    const prepared = prepare(rows, { withhold: withhold, fill: "skip" })[i];
    return SIGNALS.filter((s) => prepared[s] === null).length;
  }

  // The same industry under both ways of handling a missing number.
  function compareFill(rows, id, withhold) {
    return {
      skip: standing(explore(rows, { withhold: withhold, fill: "skip" }), id),
      zero: standing(explore(rows, { withhold: withhold, fill: "zero" }), id),
    };
  }

  const api = {
    SIGNALS: SIGNALS,
    MIN_SIGNALS: MIN_SIGNALS,
    known: known,
    percentRanks: percentRanks,
    priority: priority,
    prepare: prepare,
    explore: explore,
    order: order,
    standing: standing,
    missingCount: missingCount,
    compareFill: compareFill,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.BackbonePriority = api;
})(typeof window !== "undefined" ? window : globalThis);
