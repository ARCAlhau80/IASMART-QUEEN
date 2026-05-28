# Project Intake - IASMART-QUEEN

## Resumo do negocio

- Tipo: IA LOCAL
- Problema: UMA IA LOCAL COM CAPACIDADE SEMANTICA, AVANÇADA, CAPAZ DE INTERAGIR COM OUTRAS IAS EXTERNAS E INTERNAS, PESQUISAR NA INTERNET E MELHORAR SEU APRENDIZADO DE FORMA AUTONOMA
- Entrada: UMA IA LOCAL QUE FUNCIONE COMO ENTRADAS DE LIGUAGEM NATURAL, USANDO OLLAMA COM MODELO qwen2.5:14b
- Saida: RESPOSTAS PRECISAS, ESTAVEIS , CAPACIDADE DE MULTIPLOS AGENTES E INTEGRAÇÃO COM VSCODE
- Restricoes: SECURITY BY DESIGN, ESCALABILIDADE, SEMPRE BUSCAR PROMPTS OCULTOS OU SCRIPTS MALICIOSOS ANTES DE USAR SOLUÇÕES DE TERCEIROS E PESQUISAS

## Recomendacao da Factory

- Stack recomendada: FastAPI (Python)
- Motivo: Python e ideal para IA/ML. FastAPI serve como camada de API/inferencia. Adicione LangChain, OpenAI SDK, SpeechRecognition, CrewAI etc. conforme necessidade do agente.
- Arquitetura: ML Pipeline + Feature Engineering + Model Wrapper + Inference Endpoint
- Patterns: pipeline-pattern, strategy-pattern, adapter/provider boundary
- Riscos: Drift de dados/modelo; Latencia de inferencia; Reproducibilidade de treino; Versionamento de modelo; Fairness e bias
- Agentes iniciais: ARCHITECT, BACKEND, QA, OBSERVABILITY, KNOWLEDGE

## Consulta local

- operations/dashboard | src= | Dashboard operacional da Factory baseado em Node.js + SQLite direto no knowledge.db, com foco em leitura local, KPIs e navegacao do acervo.
- integration/api-sync | src= | Job incremental de integracao em C# que consulta API externa, compara estado local e persiste apenas o delta necessario no SQL Server.
- productivity/workflow-api | src= | Padrao de board Kanban leve em Flask com API minima de tarefas e persistencia local em SQLite, util para fluxos simples de produtividade.
