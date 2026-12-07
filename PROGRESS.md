# Progress

## Done

### 2026-12-07: v0.1 from public sources
- `backbone/fetch.py` downloads 7 public files, checks the host, and records SHA-256, size and retrieval date. `backbone/build.py` rebuilds `backbone.sqlite` in about 5 seconds: 96 industries, 1,016 occupations, 31,821 software rows, 8,189 titles.
- Real-data checks on this build: truck transportation 170,286 establishments, the same as the CBP total for NAICS 484. Of 96 industries, 66 have a BTOS average, 83 have CBP counts and 78 have Economic Census counts.
- Found while building: CBP 2023 is NAICS 2017 (D5) and its legal-form rows double count (only `lfo` "-" is used).
- 10 tests, written on tiny made-up inputs, pass locally.
- Not done: ACS age and self-employment, occupation-to-industry link, CI (see NEXT.md).
