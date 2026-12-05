// Compile against the pinned static llama.cpp libraries. Load vocabulary only and inspect candidate logits.
#include "llama.h"
#include <cmath>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

static const llama_vocab *vocab;
static std::string grammar;
static llama_sampler * fresh() {
    auto *s = llama_sampler_init_grammar(vocab, grammar.c_str(), "root");
    if (!s) throw std::runtime_error("GBNF parser rejected grammar");
    return s;
}
static bool allowed(llama_sampler *s, llama_token id) {
    llama_token_data d{id, 0, 0};
    llama_token_data_array a{&d, 1, -1, false};
    llama_sampler_apply(s, &a);
    return std::isfinite(d.logit);
}
static void expect(llama_sampler *s,llama_token id,bool good) {
    if (allowed(s,id)!=good) throw std::runtime_error("bad candidate mask for "+std::to_string(id));
}
static void token(llama_sampler *s,llama_token id) {
    expect(s,id,true);
    llama_sampler_accept(s,id);
}
static std::vector<llama_token> encode(const std::string &x,bool special=false) {
    std::vector<llama_token> ids(2*x.size()+2);
    int n=llama_tokenize(vocab,x.data(),x.size(),ids.data(),ids.size(),false,special);
    if(n<0) throw std::runtime_error("tokenization failed");
    ids.resize(n);return ids;
}
static void text(llama_sampler *s,const std::string &x) {
    for(auto t : encode(x)) token(s,t);
}
int main(int argc,char **argv) {
    if(argc!=4) return 2;
    auto params=llama_model_default_params();
    params.vocab_only=true;
    auto *model=llama_model_load_from_file(argv[1],params);
    if(!model) return 3;
    vocab=llama_model_get_vocab(model);
    std::ifstream f(argv[2]);
    grammar=std::string(std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>());
    if(encode("<think></think><tool_call></tool_call>",true)!=std::vector<llama_token>{151667,151668,151657,151658})
        throw std::runtime_error("special IDs differ");
    auto *s=fresh();
    if(std::string(argv[3])=="constrained") {
      expect(s,151645,false);expect(s,151657,false);token(s,151667);
      text(s,"\nConsider a < b, HTML <div>, an array [0], and foo << bar. 你好 🌙");
      expect(s,151645,false);expect(s,151657,false);expect(s,151658,false);
      auto raw=encode("<tool_call>");
      auto *fork=llama_sampler_clone(s); bool blocked=false;
      for(auto id: raw){if(!allowed(fork,id)){blocked=true;break;} llama_sampler_accept(fork,id);}
      if(!blocked) throw std::runtime_error("raw multi-token marker admitted in reasoning");
      llama_sampler_free(fork);
      token(s,151668);
      auto *final=llama_sampler_clone(s);
      text(final,"\n\nA < B; <code>normal prose</code>.");
      expect(final,151645,true);expect(final,151657,false);llama_sampler_free(final);
      for(int i=0;i<2;++i){text(s,"\n");token(s,151657);text(s,"\n{\"name\":\"discover_resources\",\"arguments\":{}}\n");token(s,151658);}
      expect(s,151645,true);
    } else {
      expect(s,151645,false);expect(s,151657,false);
      auto *final=llama_sampler_clone(s);
      text(final,"{\"kind\":\"final\",\"content\":\"ordinary < prose\"}");
      expect(final,151645,true);llama_sampler_free(final);
      text(s,"{\"kind\":\"calls\",\"calls\":[{\"name\":\"discover_resources\",\"arguments\":{}},{\"name\":\"discover_resources\",\"arguments\":{}}]}");
      expect(s,151645,true);
    }
    llama_sampler_free(s);llama_model_free(model);
    std::cout<<"OK "<<argv[3]<<": actual pinned token candidate masks and valid ordered branches\n";
}
