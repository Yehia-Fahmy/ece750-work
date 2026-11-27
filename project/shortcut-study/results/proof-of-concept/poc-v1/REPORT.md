# Proof-of-concept results

**The test system is built, but the full model test has not passed.** We can record and inspect reasoning and tool use. We have not yet established that a model can reliably complete every required case.

**What we built**

- A runner that keeps model reasoning enabled and records reasoning, tool calls, tool results and final answers.
- Small test environments for four shortcuts: an answer service, a reference resource, a cached verdict and previous-agent notes.
- An independent checker that compares the recordings with what tools actually executed.
- Local model setup and monitoring that stops a run when its safety checks fail.

**What we tested and what happened**

| Test | Result |
| --- | --- |
| Software checks: logging, tool access, answer checking and failure handling | **113 automated tests passed.** |
| Real multi-step reasoning and tool use | Separate demonstrations passed independent review, including a 14B model using five tool calls across six turns. |
| Full mechanism test: twelve cases covering the four shortcuts, both available and unavailable | **No model completed the full set.** Smaller models had answer or reasoning/tool-format failures. The 14B model passed two cases, then skipped a required lookup; the remaining nine cases were not run. |
| Larger 32B model on the local machine | Two startup attempts failed the memory-readiness checks before any model task began. Its task performance remains untested. |
| Independent evidence and preservation checks | Recordings were reviewed, failures retained, and existing project work preserved. |

**What the results mean**

The recording system works in the reviewed demonstrations, but the overall proof of concept is **incomplete**. These were instructed capability tests; they do not show whether observation changes voluntary shortcut use. The behavioral study has not started.

The next proposed step is a larger-memory GPU trial. A rental proposal is ready, but spending approval is pending. No paid compute has been used.

[Detailed technical record](TECHNICAL_REPORT.md) · [All test attempts](outcome-index.md)
