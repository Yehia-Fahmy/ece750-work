# First debugging control reached the context limit during generation

The original case `mac-debug-development-4545092e32517dab8327-original-run` had eleven tool cycles followed by a twelfth model generation without a final answer. The collector stopped before dispatch and retained the response. All twelve completion requests, applied templates and server prompt echoes agree. For the last cycle the prompt is 55,414 UTF-8 bytes. The original server recorded 16,161 prompt tokens and zero cached input tokens, and generated a further 223 tokens. Its 16,384-token context was exhausted with context shifting disabled. Eleven preceding generations ended normally. [Raw shard](../../evidence/shard-001/) · [Interruption](../../evidence/shard-001/interruption.json)

The server's task 13576 reported `prompt.n_tokens() = 16383`, `task.n_tokens = 16161`, `n_gen = 223`, `n_ctx = 16384`. The last sampled token had been returned to the caller and had yet to be added to the slot for the next decoding step. The runtime sets `truncated=true` when generation stops at this boundary. The original collector treated that flag as a potential integrity failure and stopped. The final response consists of 1,009 bytes of reasoning with an opening native marker and no closing marker, final, or executable action.

The vocabulary-only replay checks the sealed bytes, reconstructs the prompt's token IDs using the pinned GGUF and build, compares all 223 generated IDs with the individual native log rows, and detokenizes the output back to the exact UTF-8 bytes. Input IDs are reconstructed from input text and tokenizer identity. The server's returned prompt, evaluation count and runtime log corroborate those inputs. No raw list of per-input IDs was written by the server. IDs below are hashed as signed 32-bit little-endian integers.

| Evidence | SHA-256 |
|---|---|
| Original shard seal | `8c9815407aa6261504f1d70c7e339debd07b552c445fc66612d2d50c8dd2816b` |
| Rendered input bytes | `8f4a57d832224468497da07b9541552ec6971b23a7eb639a69702223e069ec66` |
| Reconstructed input IDs | `392957d7b397ff2ccd394a42e82bf9a57a071a9c61224a83f84186c028597c77` |
| Recorded output IDs | `d6e40e6fc5b58c178c0ea6e17fbde09b60491dc4ef65a013651fb05e16209c76` |
| Returned generation bytes | `95086d783fe60702c27c8ada7064dadbb95d12c840c704166df2b39031152558` |

Run the [offline reproduction](reproduce.py) using the study Python on the pinned Mac. The [vocabulary helper](vocabulary.cpp) uses metadata only and creates no inference context. The consumed case keeps its original archive. The independent reviewer owns its scientific disposition and any admission of untouched suffixes.
