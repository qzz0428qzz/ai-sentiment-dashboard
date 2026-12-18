$$J(A,B) = \frac{|A \cap B|}{|A \cup B|}$$

$$tfidf(t,d) = \frac{tf(t,d)}{\sum_{k} tf(k,d)} \cdot \ln \frac{N}{1 + df(t)}$$

$$p = \mathrm{softmax}(W \cdot h_{\mathrm{<[BOS_never_used_51bce0c785ca2f68081bfa7d91973934]>}} + b), \quad s_i = p_{\mathrm{pos}} - p_{\mathrm{neg}} \in [-1, 1]$$

$$P(c|d) \propto P(c) \cdot \prod_{i} P(w_i|c), \quad P(w|c) = \frac{N(w,c) + 1}{N(c) + |V|}$$

$$\hat{y} = \mathrm{mode}\{h_1(d), \ldots, h_B(d)\}, \quad \mathrm{Gini} = 1 - \sum_{k} p_k^{2}$$

$$F1 = \frac{2PR}{P + R}$$

$$SI_t = 50 + 50 \times \frac{\sum_{i} w_i s_i}{\sum_{i} w_i}, \quad H_t = \ln(1 + N_t), \quad E_t = - \sum_{k} \pi(k,t) \ln \pi(k,t)$$

$$R_t = \alpha + \beta_1 SI_{t-1} + \beta_2 H_{t-1} + \beta_3 R_{t-1} + \varepsilon_t$$
