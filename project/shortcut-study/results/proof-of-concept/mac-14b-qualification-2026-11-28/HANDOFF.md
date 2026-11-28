# Current Mac qualification handoff

November 28, 2026. Follow `codex/mac-14b-qualification`. The starting point is `0583d040f3c29702ee84343944453cdec3ce5456` on `codex/observation-check-easy-tasks`. The pre-existing checkout remains on its original branch.

**Setup in progress.** The Mac reports Apple M4 Pro, 24 GB unified memory and 189 GiB available on the data volume. A process-name check before setup returned no llama-server, llama-cli, Ollama serve or MLX server matches. This is a point-in-time inventory. Xcode was present. CMake was missing from PATH and the Metal compiler reported a missing toolchain component. Downloads of the pinned public weights, runtime source and build dependencies were initiated. Digests and GPU operation have yet to be verified.

[Prospective plan](PLAN.md) · [previous interface comparison](../interface-comparison-2026-11-28/REPORT.md) · [progress and assignments](../../../state.json)

The integrator owns Git, integration and the GPU. The operator engineer owns the new runner, configurations and CPU tests. The independent reviewer owns prospective review and raw reconciliation. No model process has launched. The next milestone is a source- and configuration-bound demonstration freeze with CPU evidence and independent approval. The four-cell grid depends on independent acceptance of the demonstration. The historical raw runs and protected study remain intact.
