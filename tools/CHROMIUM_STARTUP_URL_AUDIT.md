# Native Startup URL Audit

2026-10-25, baseline `25747b1`. This is regression coverage and a **refuted
hypothesis**, not a newly fixed command-injection vulnerability.

Inspecting the final `args.push_back(url)` alone initially suggested that an
option-shaped URL could override Chromium flags. Executing the real supervisor
disproved that assumption: its earlier startup scheme allowlist rejects those
inputs with exit2 before a browser or compositor child is launched. The proposed
extra separator change was reverted; production source SHA256 remains
`1131f950f0758fe6e920bf666ee40a6df1da238530ade0e475be2c68010ac9bf`.
Do not weaken the existing allowlist to make an invalid test pass.

`test_native_supervisor.py` now executes21 additional boundary cases under
ASan/UBSan. Twelve option-shaped, empty or unsupported-scheme inputs must fail
before children. Nine accepted HTTP/HTTPS/file/placeholder cases must retain
one literal argv entry, including whitespace, quotes, newline and switch-like
query/path content. Trusted session/workdir/panel arguments stay separate.
The about:blank placeholder remains omitted; controlled73/75 restart generations
must not replay the original explicit navigation URL.

The test children are argv recorders, not Chromium parsers or real graphics
services. No payload is interpreted as a program, launcher or native setting.
Both frozen baseline source and the current byte-identical supervisor pass the
correct expectations. Earlier fixture compilation and incorrect-expectation
failures remain retained, not presented as product failures. Full `npm test`
passes; no engine/runtime/AMR rebuild or new device/GPU/media acceptance is
implied. Existing9254 GPU/CPU artifacts and hardware evidence remain unchanged.

Evidence:
`/home/ls-jl/dictpen/chromium-artifact-archives/startup-url-boundary-20261025-cw/`.
The initial static hypothesis and failed expectations are superseded by
`baseline-guard-confirmed.json`, `current-guard-confirmed.json` and
`npm-test-final.log`. Optional `--startup-url-only --source <frozen-source>
--output <new-report>` runs only this actual-supervisor subset, not the full
host suite. The full Chromium adaptation goal remains open.
