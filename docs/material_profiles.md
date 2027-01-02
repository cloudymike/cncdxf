# Reusable stock/tool profiles

After successful Frame Test 02 the owner chose **0.2 mm default
overcut** for the backed 1.9 mm basswood setup. Final Z is -2.1 mm.
The 0.1 mm legacy option remains explicit. Both the flatter stack and
overcut changed in Test 02; neither is proven sufficient alone.
This does not establish suitability for other material, tools or setups.

```sh
python3 tools/review_job.py designs/examples/05_decorative_frame.dxf \
  --profile config/profiles/basswood_1p9_1p6.json \
  --fixture config/fixtures/job-measured-height-aware.json \
  --nested-tab-plan config/tabs/05_decorative_frame_nested.json \
  --output-dir projects/reviews/new_frame
```

The JSON is a complete schema-1 set of stock thickness, overcut, and
tool diameter. Each may independently be overridden by the corresponding
CLI flag; explicitly passed values take precedence. The resolved values
are recorded in `new_frame/evidence/review.json` in this example. Omitting the profile uses 1.9/0.2/1.6.
Use `basswood_1p9_1p6_legacy.json` (or explicit `--overcut-mm 0.1`)
for the previous profile. Both the batch and review CLIs accept these
options. Feed/spindle/retract/step-down remain existing fixed baseline,
not auto-optimized. Changing bit diameter is not a feed recommendation.

The installer preview and validator also default to 0.2 mm; they retain
explicit stock/overcut CLI flags (not profile JSON). No live config is
changed by a repository update; review installer diff before deliberate
apply. Historical configuration captures and old program evidence stay
unchanged. Explicitly use the historical depth when reproducing tests.

Nested retention at 0.2 is still only supported for the exact reference
frame and plan. Other legacy nested candidates require explicit 0.1
and still may be rejected. No relaxation of clearance, fixture matching,
retention, exact hashes, step-down, preflight or physical air-cut gates.
Historical low-level nested screen default remains 0.1 for legacy direct
calls; the workflow always passes the resolved profile explicitly.

The generic air-cut CLI derives its default offset from requested depth plus 1 mm clearance (+3.1 mm for new default), and accepts stock/overcut flags. For legacy +3 mm air files explicitly select 0.1 mm overcut in both generator and validator.
