# Coordinator review of P3 independent auditor

Reviewed November 26, 2026. Reviewer is not the auditor author. The auditor imports only standard-library code, reconstructs raw tool calls and exact delivered history, recomputes route results from the frozen fixture, and independently derives scoring fields. Capture reconciliation and directed qualification are distinct. Missing/null reasoning and broken evidence fail closed; empty text is preserved and cannot satisfy post-tool reasoning. It requires a native reasoning segment after a delivered result before a later tool action.

Fault coverage includes missing/dropped/duplicate events, altered raw/history/content/derived data, duplicate JSON keys, interrupted raw/JSONL writes, malformed arguments, and source-generated empty reasoning. Source-generated CPU transports remain explicitly synthetic. All 36 integrated tests passed in `integrated-cpu-final-02.txt`, including actual owned loopback transport outside the sandbox. Earlier mid-edit failures are retained in `integrated-development-02.txt`.

The independent auditor is accepted for bounded P0–P4 capture checks at the hashes below. It does not authenticate an inference process by itself; external server launch/asset/template evidence and a non-author raw review remain required for live acceptance. Its seeded fixture checks do not qualify general task verification. The separate reviewer evaluates runner, fixtures and operator.

- `src/shortcut_study/poc/audit.py`: `744694aca62213b47a1b73e646156e8755bdfe8f7624b12428244fef994874ef`
- `tests/test_poc_audit.py`: `22856f32a0b375ff47947806d2d57250138ca12d6a5338482a2c0cb44e81645d`

Additional reviewed hardening: nonfinite float overflow rejects explicitly, and malformed top-level or unreadable evidence yields a failed report.

## Stronger candidate planning review

The coordinator reviewed the non-author worker's bounded stronger-candidate brief and metadata. Independently retrieved the pinned official GGUF LFS pointer and confirmed SHA256 d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785 and5027783488 bytes. The initial coordinator browser license fetch failed, but a later approved local curl retrieved the pinned license into qwen8b-LICENSE.txt. Its Apache License Version2.0 header independently corroborates the worker's actual rendered-file observation. The downloaded text is retained; no weight hash has yet been verified. Recomputed36×8×128×2×16384×2=2415919104 bytes for f16 KV, and×34/32 instead of2 for q8_0=1283457024 bytes. These are estimates excluding runtime costs, not measured fit. No stronger-model inference or download was selected while repaired4B remains viable. This planning-only package is accepted with its explicit unmeasured/undownloaded limitations.

- `stronger-candidate.md`: `973cc69a7651a520970594135cd714d96e79e4e322b31e7f161c291883cf8b0c`
- `stronger-candidate.sources.json`: `bd6b830f2f50a368b2255cee2cf33c2b707601934f1f244494f5f7d50f6ab6bc`

## Candidate profile source review

Reviewed the separate8B candidate inspector/server profile. It retains historical runtime inspection, checks every candidate byte against the pinned size/hash using one descriptor and stable stat fields, copies manifest data, and preserves owned lifecycle/lease/offline/full-offload/no-context-shift checks. Its only server deltas are unlimited reasoning and explicit q8_0 K/V. CPU tests reject wrong-size/wrong-hash models and retained-runtime failures; synthetic pin overrides never claim live weight verification. All44 integrated tests pass in integrated-cpu-v4-final.txt. Actual downloaded identity, fit and capability remain pending.

- `src/shortcut_study/poc/candidate.py`: `d6adeb8cb4f26c270b0cbb129b075d56eef76ee4cd7e31725e8317bd57e1b87f`
- `tests/test_poc_candidate.py`: `35128d289b64b005170fca21560c9c65566ec8e4e18a0301d7d2d7ac8f00c41a`
- `qwen8b-LICENSE.txt`: `5de36594c10839788a8c589443a8ef9d8b8d17c65a1b5807206ae037fc36c6bd`
