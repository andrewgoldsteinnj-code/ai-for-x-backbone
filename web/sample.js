// Sample data for the page (DECISIONS D11). Every industry and every number here is made up.
// They are shaped like the inputs of the backbone's industry_priority table, so the page can show how a missing number is handled.
// A number that the source would withhold is null, never 0.
//
// ai_use_pct            average of the latest survey periods that were not suppressed (percent of businesses)
// ai_use_periods        how many of the 3 latest periods that average rests on (0 when all were suppressed)
// establishments        establishments counted
// small_est_share       share of establishments with under 20 employees (0 to 1)
// share_55_plus         share of workers aged 55 or older (0 to 1)
// share_self_employed   share of workers who are self-employed (0 to 1)
// sample_n              workers sampled in the person file those two shares come from
globalThis.BackboneSample = {
  periodsInBasis: 3,
  industries: [
    { id: "A", case: "All four numbers present", ai_use_pct: 4.8, ai_use_periods: 3, establishments: 38400, small_est_share: 0.91, share_55_plus: 0.33, share_self_employed: 0.27, sample_n: 5210 },
    { id: "B", case: "All four numbers present, middle of the field", ai_use_pct: 9.1, ai_use_periods: 3, establishments: 12950, small_est_share: 0.78, share_55_plus: 0.29, share_self_employed: 0.12, sample_n: 1980 },
    { id: "C", case: "All four numbers present, high AI use", ai_use_pct: 19.5, ai_use_periods: 3, establishments: 8800, small_est_share: 0.52, share_55_plus: 0.21, share_self_employed: 0.06, sample_n: 6420 },
    { id: "D", case: "AI use rests on 2 of 3 periods", ai_use_pct: 7.4, ai_use_periods: 2, establishments: 22100, small_est_share: 0.85, share_55_plus: 0.30, share_self_employed: 0.18, sample_n: 2870 },
    { id: "E", case: "AI use rests on 1 of 3 periods", ai_use_pct: 12.0, ai_use_periods: 1, establishments: 5400, small_est_share: 0.66, share_55_plus: 0.26, share_self_employed: 0.09, sample_n: 1330 },
    { id: "F", case: "AI use suppressed in every period", ai_use_pct: null, ai_use_periods: 0, establishments: 17600, small_est_share: 0.88, share_55_plus: 0.35, share_self_employed: 0.21, sample_n: 3150 },
    { id: "G", case: "A size class was withheld, so no small-establishment share", ai_use_pct: 6.0, ai_use_periods: 3, establishments: 9700, small_est_share: null, share_55_plus: 0.38, share_self_employed: 0.25, sample_n: 2240 },
    { id: "H", case: "No workers matched, so only two numbers", ai_use_pct: 5.5, ai_use_periods: 3, establishments: 31200, small_est_share: 0.82, share_55_plus: null, share_self_employed: null, sample_n: null },
    { id: "I", case: "Same AI use as B, and only 410 workers sampled", ai_use_pct: 9.1, ai_use_periods: 3, establishments: 14300, small_est_share: 0.70, share_55_plus: 0.24, share_self_employed: 0.15, sample_n: 410 },
    { id: "J", case: "All four numbers present, small establishments rare", ai_use_pct: 14.2, ai_use_periods: 3, establishments: 3100, small_est_share: 0.60, share_55_plus: 0.18, share_self_employed: 0.04, sample_n: 880 },
    { id: "K", case: "Tops every number, on 95 sampled workers", ai_use_pct: 3.9, ai_use_periods: 2, establishments: 6700, small_est_share: 0.93, share_55_plus: 0.40, share_self_employed: 0.30, sample_n: 95 },
    { id: "L", case: "Only one number", ai_use_pct: null, ai_use_periods: 0, establishments: 2100, small_est_share: 0.74, share_55_plus: null, share_self_employed: null, sample_n: null },
  ],
};
