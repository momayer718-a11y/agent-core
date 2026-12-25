# 读过的两种 Praxis

项目名有歧义。这里按拼装机制的相关程度选取两个公开仓库，阅读固定版本，没有安装包、复制外部实现、引入其提示词或调用它们的模型。

- [Praxis-Agent-Architecture/Praxis 的组合示例](https://github.com/Praxis-Agent-Architecture/Praxis/blob/08d9c2a281586f369aa756d72ae5018d3a104c66/examples/fullstack/agents/repoInspector/agent.ts) 把身份、主模型、候选模型、工具策略、持久化、会话和状态分别声明。实验将模型席位、手取或接线留下的工具、触点和全新上下文分别管理。调换工具与调换模型是不同操作。
- [xiaoyinglei/praxis-agent-runtime 请求装配](https://github.com/xiaoyinglei/praxis-agent-runtime/blob/f980e17f905df9b27967a977f86ab2e761ade4c0/praxis/core/request.py) 分开处理当前可用的工具、上下文、观测和工作状态。[架构说明](https://github.com/xiaoyinglei/praxis-agent-runtime/blob/f980e17f905df9b27967a977f86ab2e761ade4c0/docs/architecture.md) 记录工具请求、结果和执行证据。实验提供按需查看的插槽、主动触感和独立回执，观察过的内容和实际执行分别计数。
- 世界规则、局部触点、旧样本的转写和因果对照均为本地独立实现。合成回执与代码分开保存，使用与 Agent Core 一致的受信本机边界。没有训练模型。
