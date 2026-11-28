# Sources checked November 28, 2026

- [Official Qwen function calling guide](https://qwen.readthedocs.io/en/latest/framework/function_call.html): Qwen-Agent can wrap a plain compatible endpoint; thinking mode and explicit post-reasoning tool actions are supported. Avoid reasoning stopwords.
- [Pinned Nous implementation](https://github.com/QwenLM/Qwen-Agent/blob/31a4d36d123688581a9e9744427272b33ce940e0/qwen_agent/llm/fncall_prompts/nous_fncall_prompt.py): snapshot and Apache license in upstream/. We use a labeled stdlib adaptation of its text preprocessing, not the high-level agent loop or permissive streaming parser.
- [Pinned server](https://github.com/ggml-org/llama.cpp/tree/8bb3cf0d2): existing owned local server, model bytes and template remain pinned.

This compares an interface bundle (prompt formatting, history serialization, client parsing and absence of native tool grammar), not a single causal change. No external experimental inference.
- [Pinned server parser generator](https://github.com/ggml-org/llama.cpp/blob/8bb3cf0d2/common/chat-auto-parser-generator.cpp#L58): absent tools/schema disables native tool grammar; content-only action tail remains separate from native reasoning extraction. Independent reviewer checked this before inference, addressing whether the server would unexpectedly reinterpret textual calls as native actions.
