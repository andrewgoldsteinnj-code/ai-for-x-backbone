(function () {
  "use strict";
  const P = globalThis.BackbonePriority;
  const S = globalThis.BackboneSample;
  const $ = (id) => document.getElementById(id);

  const TOTAL = P.SIGNALS.length;
  const FIRST = "A";
  const NAME = {
    ai_use_pct: "AI use",
    small_est_share: "Small establishments",
    share_55_plus: "Workers 55 or older",
    share_self_employed: "Self-employed workers",
  };
  const MEANING = {
    ai_use_pct: "Percent of businesses using AI. Lower ranks higher.",
    small_est_share: "Share of establishments with under 20 employees. Higher ranks higher.",
    share_55_plus: "Share of workers aged 55 or older. Higher ranks higher.",
    share_self_employed: "Share of workers who are self-employed. Higher ranks higher.",
  };
  const MARK_BOX = {
    ai_use_pct: "w-ai-use",
    small_est_share: "w-small",
    share_55_plus: "w-older",
    share_self_employed: "w-self",
  };

  // Everything the page shows is put in with textContent or setAttribute, never as markup.
  function el(tag, props, children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (k === "class") node.className = v;
      else node.setAttribute(k, v);
    }
    for (const child of children || []) node.append(child);
    return node;
  }
  function replace(node, children) { node.replaceChildren(...children); }
  function industry(id) { return S.industries.find((row) => row.id === id); }
  function count(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }

  // ---- reading the controls ----------------------------------------------------------------------

  function readState() {
    const id = $("industry").value;
    const marked = P.SIGNALS.filter((s) => $(MARK_BOX[s]).checked);
    const withhold = {};
    if (marked.length > 0) withhold[id] = marked;
    return { id: id, withhold: withhold, fill: $("fill-zero").checked ? "zero" : "skip" };
  }
  function clearMarks() {
    for (const s of P.SIGNALS) $(MARK_BOX[s]).checked = false;
  }

  // ---- the four numbers --------------------------------------------------------------------------

  function valueText(signal, value) {
    return signal === "ai_use_pct" ? value.toFixed(1) + "%" : Math.round(value * 100) + "%";
  }

  // What a number rests on, in the backbone's own terms (DECISIONS D4: a missing value is never zero).
  function basisText(row, signal, missing, state, marked) {
    if (missing && state.fill === "zero") {
      return (marked ? "You marked this as not measured. " : "") + "It is counted as 0 here, and ranked as if 0 were a real measurement.";
    }
    if (marked) return "You marked this as not measured, so the sample value is ignored.";
    const periods = S.periodsInBasis;
    if (signal === "ai_use_pct") {
      if (row.ai_use_pct === null) {
        return "Suppressed in all " + periods + " of the latest survey periods, so there is no number. It is not counted as 0.";
      }
      return row.ai_use_periods === periods
        ? "Average of the latest " + periods + " survey periods."
        : "Average of " + row.ai_use_periods + " of the latest " + periods + " survey periods. Suppressed periods are skipped.";
    }
    if (signal === "small_est_share") {
      return row.small_est_share === null
        ? "A size class was withheld, so the share is not worked out from the classes that are left (DECISIONS D4)."
        : "From " + count(row.establishments) + " establishments counted.";
    }
    return row[signal] === null
      ? "No workers matched this industry in the person file, so there is no number."
      : "From " + count(row.sample_n) + " sampled workers in the person file. Small samples are noisy.";
  }

  function rankText(rank, detail, missing) {
    if (rank === null) {
      return missing ? "Not ranked: there is no number to rank." : "Not ranked: no other industry has this number.";
    }
    return "Rank " + rank.toFixed(3) + ". Beats " + detail.beaten + " of the " + detail.others + " other industries that have this number.";
  }

  function renderSignals(row, result, state) {
    const marked = state.withhold[row.id] || [];
    replace($("signals"), P.SIGNALS.map((signal) => {
      const isMarked = marked.includes(signal);
      const missing = isMarked || !P.known(row[signal]);
      let value;
      if (missing) value = state.fill === "zero" ? "Missing, counted as 0" : "Missing";
      else value = valueText(signal, row[signal]);
      return el("li", { class: "signal" + (missing ? " missing" : "") }, [
        el("span", { class: "signal-name" }, [NAME[signal]]),
        el("span", { class: "signal-meaning" }, [MEANING[signal]]),
        el("span", { class: "signal-value" }, [value]),
        el("span", { class: "signal-rank" }, [rankText(result.ranks[signal], result.detail[signal], missing)]),
        el("span", { class: "signal-basis" }, [basisText(row, signal, missing, state, isMarked)]),
      ]);
    }));
  }

  // ---- the score, the place and the two ways of handling a gap -------------------------------------

  function restsOn(used) {
    return "rests on " + used + " of " + TOTAL + " numbers";
  }
  function scoreText(result) {
    if (result.priority_score === null) {
      return "No priority score. It " + restsOn(result.signals_used) + ", and a score needs at least " + P.MIN_SIGNALS + ".";
    }
    return "Priority score " + result.priority_score.toFixed(3) + ", the average of the ranks it has. It " + restsOn(result.signals_used) + ".";
  }
  function placeText(stand) {
    if (stand.place === null) return "It has no place, because it has no score.";
    return "Place " + stand.place + " of " + stand.of + " industries that have a score. Equal scores share a place.";
  }
  function standingText(stand) {
    if (stand.score === null) {
      return "no score (it " + restsOn(stand.used) + ", and a score needs at least " + P.MIN_SIGNALS + ")";
    }
    return "score " + stand.score.toFixed(3) + ", place " + stand.place + " of " + stand.of + " (it " + restsOn(stand.used) + ")";
  }

  function renderCompare(row, state) {
    const both = P.compareFill(S.industries, row.id, state.withhold);
    const missing = P.missingCount(S.industries, row.id, state.withhold);
    const lines = [
      el("p", {}, ["Skipped, as the build does: " + standingText(both.skip) + "."]),
      el("p", {}, ["Counted as 0: " + standingText(both.zero) + "."]),
    ];
    if (missing > 0) {
      lines.push(el("p", { class: "meta" }, [
        "Counting as 0 fills in " + missing + " of this industry's " + TOTAL + " numbers with a value nobody measured, so the score looks like a measurement and is not one.",
      ]));
    } else {
      lines.push(el("p", { class: "meta" }, [
        "This industry has all " + TOTAL + " numbers, so nothing is filled in for it. Its score can still move, because a rank depends on the other industries, and some of them have a number missing.",
      ]));
    }
    replace($("compare"), lines);
  }

  // ---- all twelve ------------------------------------------------------------------------------------

  function renderRanking(results, selected) {
    const head = el("thead", {}, [el("tr", {}, ["Place", "Industry", "Priority score", "Numbers used", "About this sample"].map(
      (h) => el("th", { scope: "col" }, [h]),
    ))]);
    const body = P.order(results).map((r) => {
      const stand = P.standing(results, r.id);
      const attrs = r.id === selected ? { class: "selected", "aria-current": "true" } : {};
      return el("tr", attrs, [
        el("td", {}, [stand.place === null ? "none" : String(stand.place)]),
        el("th", { scope: "row" }, ["Sample industry " + r.id]),
        el("td", {}, [r.priority_score === null ? "no score" : r.priority_score.toFixed(3)]),
        el("td", {}, [r.signals_used + " of " + TOTAL]),
        el("td", {}, [industry(r.id).case]),
      ]);
    });
    replace($("ranking"), [el("table", { class: "matrix" }, [head, el("tbody", {}, body)])]);
  }

  function render() {
    const state = readState();
    const row = industry(state.id);
    const results = P.explore(S.industries, { withhold: state.withhold, fill: state.fill });
    const mine = results.find((r) => r.id === state.id);
    $("industry-note").textContent = "About this sample: " + row.case + ".";
    renderSignals(row, mine, state);
    $("score").textContent = scoreText(mine);
    $("place").textContent = placeText(P.standing(results, state.id));
    renderCompare(row, state);
    renderRanking(results, state.id);
  }

  // ---- wiring ------------------------------------------------------------------------------------------

  function start() {
    replace($("industry"), S.industries.map((r) => el("option", { value: r.id }, ["Sample industry " + r.id + ": " + r.case])));
    $("industry").value = FIRST;
    $("industry").addEventListener("change", () => { clearMarks(); render(); });
    for (const signal of P.SIGNALS) $(MARK_BOX[signal]).addEventListener("change", render);
    for (const id of ["fill-skip", "fill-zero"]) $(id).addEventListener("change", render);
    $("reset").addEventListener("click", () => {
      clearMarks();
      $("fill-skip").checked = true;
      $("fill-zero").checked = false;
      render();
    });
    render();
  }

  start();
})();
