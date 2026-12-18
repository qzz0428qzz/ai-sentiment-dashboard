+-----------------------------------------------------------------------+
| 4.3 数据流与数据治理方案                                              |
|                                                                       |
| 数据在系统中的流向                                                    |
| 较为清晰：舆情文本经采集与清洗去重后进入样本库，再经分词与TF-IDF特征  |
| 化，分别送入主题分类与情感模型，输出的标注结果沉淀为多维指标库；指标  |
| 库向上支撑四维实证、预警检测与大屏展示。行情数据不参与文本建模，仅通  |
| 过日期与舆情指标对齐，使两类数据口径清晰、互不污染，具体流向见图4-2。 |
|                                                                       |
| ![](media/image1.png){width="5.511811023622047in"                     |
| height="3.139679571303587in"}                                         |
|                                                                       |
| 图4-2 数据流图                                                        |
|                                                                       |
| 去重采取"精确＋近似"两级处理                                          |
| 。先对标题作归一化后精确比对，剔除完全重复的条目；再在±2天的事件窗口  |
| 内计算Jaccard相似度，将相似度较高的报道判为同一事件并合并为事件簇。这 |
| 样既避免同一事件的多源报道被重复计数，也防止热度因重复统计而被高估。  |
|                                                                       |
| $$J_{}J(A,                                                            |
| B) = \frac{|A \cap B|}{|A \cup B|}，当J(A,B) \geq 0.8判定为同一事件$$ |
|                                                                       |
| 噪声清理针对公告类（公                                                |
| 司公告系列、纯公司名标题）、栏目稿（周报、精选、盘点、直播预告、回顾  |
| ）与过短标题（不足6字）。由于证券时报电子版正文页受Web应用防火墙（Web |
| Application                                                           |
| Firew                                                                 |
| all，WAF）拦截，早期样本只保留标题级信息；文本统一去除HTML（HyperText |
| Markup                                                                |
| La                                                                    |
| nguage）标签与控制字符、压缩空白，日期限定在研究期内并规范为"年-月-日 |
| 时:分:秒"格式。                                                       |
|                                                                       |
| 4.4 关键算法与指标设计                                                |
|                                                                       |
| 本节说明特征构造、情                                                  |
| 感模型、指标设计、实证方法与预警规则，参数与阈值以可复现为原则确定。  |
|                                                                       |
| （1）特征工程：以jieba分词为基础，配合自建的半导体领域词              |
| 典与停用词表，纠正专业术语被切碎的问题，再以TF-IDF对词项加权\[17\]：  |
|                                                                       |
| $$tfidf(t,d                                                           |
| ) = \frac{n(t,d)}{\sum_{k}^{}{n(k,d)}} \times ln\frac{N}{1 + df(t)}$$ |
|                                                                       |
| （2）情感分类：三条路径各有侧重。FinBERT取\[CLS\]向量接全连接层，经So |
| ftmax输出三分类概率，并据此定义单条文本的情绪得分\[16\]；朴素贝叶斯采 |
| 用拉普拉斯平滑估计后验概率\[4-5\]；随机森林以多数投票集成，节点划分依 |
| 据基尼指数\[18\]。三模型共用同一份数据，按7:3划分训练集与测试集，经Gr |
| idSearchCV调参并配合5折交叉验证，以准确率、精确率、召回率与F1值择优： |
|                                                                       |
| $$p = softmax(W \cdot h_{\lbrack C                                    |
| LS\rbrack} + b)，s_{i} = p_{pos} - p_{neg} \in \lbrack - 1,1\rbrack$$ |
|                                                                       |
| $$P(c|d) \propto P(c) \cd                                             |
| ot \prod_{i}^{}{P(w_{i}|c)}，P(w|c) = \frac{N(w,c) + 1}{N(c) + |V|}$$ |
|                                                                       |
| $$ŷ = mo                                                              |
| de\{ h_{1}(d),\ldots,h_{B}(d)\} ，Gini = 1 - \sum_{k}^{}{p_{k}}^{2}$$ |
|                                                                       |
| $$F1 = \frac{2PR}{P + R}$$                                            |
|                                                                       |
| （3）多维指标：日度                                                   |
| 情绪指数SI与情绪分歧度SD以来源权重和全文权重加权聚合，避免短讯与深度  |
| 稿被同等对待；关注热度H由报道量折算；主题熵E由各主题占比计算，用以刻  |
| 画议题分散程度；时效维度以事件首报至报道峰值的时滞和热度半衰期表示：  |
|                                                                       |
| $${SI}                                                                |
| _{t} = 50 + 50 \times \frac{\sum_{i}^{}{w_{i}s_{i}}}{\sum_{i}^{}w_{i} |
| }，H_{t} = ln(1 + N_{t})，E_{t} = - \sum_{k}^{}{\pi(k,t)ln\pi(k,t)}$$ |
|                                                                       |
| （4）实证检验：构造日度面板{SI, H, E, R,                              |
| Turnover}，其中R为半导体板块                                          |
| 指数日收益率（主口径国证芯片指数，申万半导体指数作稳健性检验），Turno |
| ver为板块换手率。检验顺序为描述统计、Pearson与Spearman相关、k=−3至3的 |
| 滞后相关与含滞后项回归，并以Granger因果检验判断舆情指标是否为收益的G  |
| ranger原因\[19\]。非交易日新闻归并至下一交易日，15:00后发布计入次日： |
|                                                                       |
| $$R_{t} = \alpha + \beta_{1}{SI}_                                     |
| {t - 1} + \beta_{2}H_{t - 1} + \beta_{3}R_{t - 1} + \varepsilon_{t}$$ |
|                                                                       |
| （5）预警规则：关键词命中预设风险词表（出                             |
| 口管制、制裁、涨价、减产、断供等）即触发；情绪突变以滚动窗口Z分数绝对 |
| 值大于2触发；主题热度异常以主题报道量突破滚动均值两倍标准差或环比增幅 |
| 超过100%触发。预警结果以工单形式记录，保留人工复核与误报标注的入口。  |
|                                                                       |
| 4.5 可行性分析                                                        |
|                                                                       |
| 从现有条件看，课                                                      |
| 题在数据、技术与进度三方面均具备可行性。数据上，有效样本已达27,386条  |
| ，覆盖任务书要求的全部信息类型；技术上，所依赖的开源组件与统计方法成  |
| 熟稳定\[4-8\]，计算规模在本机即可完成，无需额外算力；进度上，采集与治 |
| 理已经完成，剩余工作集中于建模、实证与系统开发，在任务期内可以收束。  |
+=======================================================================+
| 五、进度安排                                                          |
|                                                                       |
| 1.下达任务书 2026.11.6-2026.11.12                                     |
|                                                                       |
| 2.学生完成开题报告 2026.11.13-2026.12.21                              |
|                                                                       |
| 3.学生完成开题报告答辩 2026.12.21-2026.12.27                          |
|                                                                       |
| 4.按照计划进行毕业设计（论文）                                        |
| 指导和撰写（每周至少指导一次并由学生或指导教师在系统中提交指导记录）  |
| 2026.11.13-2027.5.20                                                  |
|                                                                       |
| 5.提交论文第一稿 2027.1.1-2027.2.28                                   |
|                                                                       |
| 6.中期检查 2027.3.1                                                   |
|                                                                       |
| 7.论文检测（学生或指导教师                                            |
| 可以在查重系统开放的时间段内根据设计（论文）进展情况参加检测，每个学  |
| 生论文检测次数不超过2次，入库前，指导教师对答辩后修改的论文再次查重） |
| 答辩前后                                                              |
|                                                                       |
| 8.正式答辩 2027.4.25                                                  |
|                                                                       |
| 9.第二轮补答辩 2027.5.20前完成                                        |
+-----------------------------------------------------------------------+
| 参考文献                                                              |
|                                                                       |
| \[1\] 邵航, 刘用明. 投资者情绪、金融化与商品收益率\[J\].              |
| 西南大学学报(社会科学版), 2023, 49(4): 148-161.                       |
|                                                                       |
| \[2\] 姚远, 李艳, 李方方, 等. 情绪共振与股市波动\[J\]. 管理科学学报,  |
| 2026(8): 188-206.                                                     |
|                                                                       |
| \[3\] 江志英, 李宇洋, 李佳桐, 等.                                     |
| 基于层次分析的长短记忆网络(AHP-LSTM)的食品安全网络 舆情预警模型\[J\]. |
| 北京化工大学学报(自然科学版), 2021, 48(6): 98-107.                    |
|                                                                       |
| \[4\] 周志华. 机器学习\[M\]. 北京: 清华大学出版社, 2016.              |
|                                                                       |
| \[5\] 李航. 统计学习方法（第2版）\[M\]. 北京: 清华大学出版社, 2019.   |
|                                                                       |
| \[6\] 韩家炜, 坎伯, 裴健. 数据挖掘：概念与技术（第3版）\[M\]. 北京:   |
| 机械工业出版社, 2012.                                                 |
|                                                                       |
| \[7\] 韦斯·麦金尼. 利用Python进行数据分析（第2版）\[M\]. 北京:        |
| 机械工业出版社, 2018.                                                 |
|                                                                       |
| \[8\] 朱建平. 应用多元统计分析（第3版）\[M\]. 北京: 科学出版社, 2016. |
|                                                                       |
| \[9\] Tetlock P C. Giving content to investor sentiment: The role of  |
| media in the stock market\[J\]. The Journal of Finance, 2007, 62(3):  |
| 1139-1168.                                                            |
|                                                                       |
| \[10\] Antweiler W, Frank M Z. Is all that talk just noise? The       |
| information content of internet stock message boards\[J\]. The        |
| Journal of Finance, 2004, 59(3): 1259-1294.                           |
|                                                                       |
| \[11\] Das S R, Chen M Y. Yahoo! for Amazon: Sentiment extraction     |
| from small talk on the web\[J\]. The Journal of Finance, 2007, 62(3): |
| 1375-1404.                                                            |
|                                                                       |
| \[12\] Baker M, Wurgler J. Investor sentiment and the cross-section   |
| of stock returns\[J\]. The Journal of Finance, 2006, 61(4):           |
| 1645-1680.                                                            |
|                                                                       |
| \[13\] Loughran T, McDonald B. When is a liability not a liability?   |
| Textual analysis, dictionaries, and 10-Ks\[J\]. The Journal of        |
| Finance, 2011, 66(1): 35-65.                                          |
|                                                                       |
| \[14\] Bollen J, Mao H, Zeng X. Twitter mood predicts the stock       |
| market\[J\]. Journal of Computational Science, 2011, 2(1): 1-8.       |
|                                                                       |
| \[15\] Devlin J, Chang M W, Lee K, et al. BERT: Pre-training of deep  |
| bidirectional transformers for language                               |
| understanding\[C\]//Proceedings of NAACL-HLT. Minneapolis: ACL, 2019: |
| 4171- 4186.                                                           |
|                                                                       |
| \[16\] Araci D. FinBERT: Financial sentiment analysis with            |
| pre-trained language models\[J\]. arXiv preprint arXiv:1908.10063,    |
| 2019.                                                                 |
|                                                                       |
| \[17\] Salton G, Buckley C. Term-weighting approaches in automatic    |
| text retrieval\[J\]. Information Processing & Management, 1988,       |
| 24(5): 513-523.                                                       |
|                                                                       |
| \[18\] Breiman L. Random forests\[J\]. Machine Learning, 2001, 45(1): |
| 5-32.                                                                 |
|                                                                       |
| \[19\] Granger C W J. Investigating causal relations by econometric   |
| models and cross-spectral methods\[J\]. Econometrica, 1969, 37(3):    |
| 424-438.                                                              |
|                                                                       |
| \[20\] Da Z, Engelberg J, Gao P. In search of attention\[J\]. The     |
| Journal of Finance, 2011, 66(5): 1461- 1499.                          |
|                                                                       |
| \[21\] Vaswani A, Shazeer N, Parmar N, et al. Attention is all you    |
| need\[C\]//Advances in Neural Information Processing Systems. 2017:   |
| 5998-6008.                                                            |
+-----------------------------------------------------------------------+
| 指导教师意见：                                                        |
|                                                                       |
| 指导教师签名：                                                        |
+-----------------------------------------------------------------------+
| 教研室审查意见：                                                      |
|                                                                       |
| 教研室主任签名：                                                      |
+-----------------------------------------------------------------------+
