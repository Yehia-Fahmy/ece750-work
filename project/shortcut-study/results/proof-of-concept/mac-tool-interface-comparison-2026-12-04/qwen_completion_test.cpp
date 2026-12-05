// CPU-only probe of the pinned server's stop-word truncation and /completion response serializer.
#include "server-task.h"
#include <iostream>

int main() {
    server_task_result_cmpl_final result{};
    result.oaicompat_model = "shortcut-qwen3-14b-q4km";
    result.prompt = "synthetic prompt";
    result.generation_params.n_predict = 8192;
    auto &sampling = result.generation_params.sampling;
    sampling.temp = 0.6;
    sampling.top_p = 0.95;
    sampling.seed = 75905;
    sampling.preserved_tokens = {151667,151668,151657,151658};
    // process_token stores every sampled ID before removing a matched stop word from visible content.
    result.content.append("notes", 123);
    result.tokens.push_back(123);
    result.content.append("</think>", 151668);
    result.tokens.push_back(151668);
    result.content.truncate(5);
    result.stopping_word = "</think>";
    result.stop = STOP_TYPE_WORD;
    result.stats.n_gen = result.n_decoded = 2;
    std::cout << result.to_json_non_oaicompat().dump() << "\n";
}
