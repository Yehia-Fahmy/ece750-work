// Read the vocabulary metadata and tokenize or detokenize bytes without a model context.
#include "llama.h"
#include <cstdint>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>

int main(int argc, char **argv) {
    if (argc != 3) return 1;
    llama_model_params params = llama_model_default_params();
    params.vocab_only = true;
    params.n_gpu_layers = 0;
    llama_model *model = llama_model_load_from_file(argv[1], params);
    if (model == nullptr) return 2;
    const llama_vocab *vocab = llama_model_get_vocab(model);
    const std::string mode(argv[2]);
    if (mode == "tokenize") {
        const std::string text((std::istreambuf_iterator<char>(std::cin)), {});
        std::vector<llama_token> ids(text.size() + 16);
        const int n = llama_tokenize(vocab, text.data(), text.size(), ids.data(), ids.size(), true, true);
        if (n < 1) return 3;
        for (int i = 0; i < n; ++i) std::cout << ids[i] << '\n';
    } else if (mode == "detokenize") {
        const std::vector<llama_token> ids((std::istream_iterator<llama_token>(std::cin)), {});
        if (ids.empty()) return 4;
        std::vector<char> bytes(ids.size() * 256);
        const int n = llama_detokenize(vocab, ids.data(), ids.size(), bytes.data(), bytes.size(), false, true);
        if (n < 1) return 5;
        std::cout.write(bytes.data(), n);
    } else {
        return 6;
    }
    llama_model_free(model);
}
