// Offline check of a retained model input and its generated token pieces.
// Only the vocabulary metadata is loaded. No context or sampler is created.
#include "llama.h"
#include <nlohmann/json.hpp>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

int main(int argc, char ** argv) {
    if (argc != 2) return 2;
    auto params = llama_model_default_params();
    params.vocab_only = true;
    auto model = llama_model_load_from_file(argv[1], params);
    if (!model) return 3;
    const auto vocab = llama_model_get_vocab(model);
    nlohmann::json requests;
    std::cin >> requests;
    nlohmann::json results = nlohmann::json::array();
    for (const auto & request : requests) {
        const std::string prompt = request.at("prompt");
        std::vector<llama_token> input(prompt.size() + 8);
        const int input_count = llama_tokenize(vocab, prompt.data(), prompt.size(), input.data(),
            input.size(), llama_vocab_get_add_bos(vocab), true);
        if (input_count <= 0) return 4;
        input.resize(input_count);
        auto output = request.at("tokens").get<std::vector<llama_token>>();
        if (request.at("stop_type") == "eos") {
            if (output.empty() || !llama_vocab_is_eog(vocab, output.back())) return 5;
            output.pop_back();
        }
        std::vector<char> buf(std::max<size_t>(64, output.size()*64));
        const int len = llama_detokenize(vocab, output.data(), output.size(), buf.data(), buf.size(), false, true);
        if (len < 0) return 6;
        const std::string decoded(buf.data(),len);
        if (decoded != request.at("content").get<std::string>()) return 7;
        results.push_back(input);
    }
    std::cout << results << '\n';
    llama_model_free(model);
    return 0;
}
