# 🎙️ AI Interview Coach

### AI-Powered Conversational Interview Platform

> **Practice smarter. Interview better. Improve with evidence.**

AI Interview Coach is an AI-powered conversational interview simulation platform that transforms a target role or job description into a structured, role-specific interview, conducts adaptive multi-turn conversations, evaluates candidate responses using evidence-grounded LLM workflows, and generates actionable performance insights.

Unlike a conventional chatbot, the system is designed as a **structured conversational workflow** with explicit state management, separate interviewer and evaluator pipelines, deterministic workflow control, versioned prompts, structured outputs, automated evaluation, and persistent performance analytics.

---

## ✨ Overview

Preparing for interviews often means practicing with generic questions and receiving subjective feedback.

AI Interview Coach approaches the problem differently.

A candidate provides a target role and optionally a job description. The system analyzes the requirements, creates an interview blueprint, conducts a multi-turn interview, evaluates responses against structured rubrics, and produces an evidence-based performance report.

### Core Pipelines

```text
Job Role / Job Description
            │
            ▼
     ┌─────────────────┐
     │   Role Analyzer │
     └────────┬────────┘
              │
              ▼
        RoleProfile
              │
              ▼
   ┌──────────────────────┐
   │ Interview Blueprint  │
   │      Generator       │
   └──────────┬───────────┘
              │
              ▼
      Interview Blueprint
              │
              ▼
   ┌──────────────────────┐
   │ Conversation          │
   │ Orchestrator          │
   └──────────┬───────────┘
              │
              ▼
   ┌──────────────────────┐
   │   LLM Interviewer    │
   └──────────┬───────────┘
              │
              ▼
        Candidate Answer
              │
              ▼
   ┌──────────────────────┐
   │   Evaluation Engine  │
   └──────────┬───────────┘
              │
              ▼
    Evidence + Scores + Gaps
              │
              ▼
   ┌──────────────────────┐
   │ Feedback / Report     │
   │       Engine          │
   └──────────┬───────────┘
              │
              ▼
         Final Report
              │
              ▼
          PostgreSQL
              │
              ▼
       Analytics / History


🎯 Key Features
- 🧠 Role and Job Description analysis
- 📋 Structured interview blueprint generation
- 💬 Multi-turn conversational interviews
- 🎭 Role-based interviewer persona
- 🔍 Adaptive follow-up questions
- 🧪 Separate LLM evaluation workflow
- 📊 Rubric-based response evaluation
- 🧾 Evidence-grounded scoring
- 💡 Personalized improvement recommendations
- 🔄 Zero-shot and few-shot evaluation strategies
- 📝 Version-controlled prompt registry
- 🎙️ Text and voice interview modes
- 🗣️ Browser Web Speech API integration
- 📈 Performance analytics and historical comparison
- 🧪 Automated benchmark and regression evaluation
- 🔐 JWT authentication
- 🛡️ Prompt-injection and untrusted-input boundaries
- 🐘 PostgreSQL persistence
- 🐳 Dockerized development environment
- ⚙️ CI with automated linting, type checking and tests
🏗️ System Architecture
#chatgpt-mermaid-_r_nt_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-_r_nt_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_nt_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_nt_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_nt_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-_r_nt_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-_r_nt_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-_r_nt_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-_r_nt_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-_r_nt_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-_r_nt_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_nt_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_nt_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-_r_nt_ p{margin:0;}#chatgpt-mermaid-_r_nt_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-_r_nt_ .label text,#chatgpt-mermaid-_r_nt_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ .node rect,#chatgpt-mermaid-_r_nt_ .node circle,#chatgpt-mermaid-_r_nt_ .node ellipse,#chatgpt-mermaid-_r_nt_ .node polygon,#chatgpt-mermaid-_r_nt_ .node path{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_nt_ .rough-node .label text,#chatgpt-mermaid-_r_nt_ .node .label text,#chatgpt-mermaid-_r_nt_ .image-shape .label,#chatgpt-mermaid-_r_nt_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-_r_nt_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-_r_nt_ .rough-node .label,#chatgpt-mermaid-_r_nt_ .node .label,#chatgpt-mermaid-_r_nt_ .image-shape .label,#chatgpt-mermaid-_r_nt_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-_r_nt_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-_r_nt_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_nt_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-_r_nt_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-_r_nt_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-_r_nt_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_nt_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-_r_nt_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_nt_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-_r_nt_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-_r_nt_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-_r_nt_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_nt_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-_r_nt_ .icon-shape,#chatgpt-mermaid-_r_nt_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_nt_ .icon-shape p,#chatgpt-mermaid-_r_nt_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-_r_nt_ .icon-shape .label rect,#chatgpt-mermaid-_r_nt_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_nt_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-_r_nt_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-_r_nt_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_nt_ [data-look="neo"].node rect,#chatgpt-mermaid-_r_nt_ [data-look="neo"].cluster rect,#chatgpt-mermaid-_r_nt_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-_r_nt_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_nt_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-_r_nt_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-_r_nt_-gradient);stroke-width:1px;}#chatgpt-mermaid-_r_nt_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_nt_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-_r_nt_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-_r_nt_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_nt_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-_r_nt_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-_r_nt_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_nt_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-_r_nt_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_nt_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_nt_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_nt_ .node tspan[font-weight="normal"],#chatgpt-mermaid-_r_nt_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-_r_nt_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-width:1px;}#chatgpt-mermaid-_r_nt_ .node rect,#chatgpt-mermaid-_r_nt_ .node circle,#chatgpt-mermaid-_r_nt_ .node ellipse,#chatgpt-mermaid-_r_nt_ .node polygon,#chatgpt-mermaid-_r_nt_ .node path{fill:rgb(0, 40, 77);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-_r_nt_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-_r_nt_ .node.mermaid-decision .label-container{fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-dasharray:2,2;}#chatgpt-mermaid-_r_nt_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-_r_nt_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_nt_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Evaluation InfrastructurePersistenceLLM ProvidersBackend — FastAPIFrontend — React + TypeScriptBenchmark HarnessMetrics & RegressionPrompt RegistryPostgreSQLOpenAIAnthropicFakeLLMProviderAuthenticationSession ManagerConversation OrchestratorRole AnalyzerInterview Blueprint GeneratorInterviewer EngineEvaluation EngineReport EngineLLM GatewayInterview UIVoice LayerDashboardReport & Analytics👤 Candidate





🧠 Architectural Principles
The system is built around several core principles.
1. Interviewer ≠ Evaluator
The interviewer is optimized for:
- natural conversation
- probing
- role-specific questioning
- maintaining candidate engagement
The evaluator is optimized for:
- consistent scoring
- rubric adherence
- evidence extraction
- identifying gaps
They use separate prompts, schemas and code paths.
                    ┌─────────────────────┐
                    │    Interviewer      │
                    │                     │
Candidate ◄────────►│ Natural Conversation│
                    └─────────────────────┘


                    ┌─────────────────────┐
Candidate Answer ──►│     Evaluator       │
                    │                     │
                    │ Rubric + Evidence   │
                    │ + Score + Gaps      │
                    └─────────────────────┘


2. LLM generates content; Python controls workflow
The LLM does not decide the application's state transitions.
              LLM
               │
       ┌───────┴────────┐
       │ Generates      │
       │ structured     │
       │ content        │
       └───────┬────────┘
               │
               ▼
       Pydantic Validation
               │
               ▼
       Python Orchestrator
               │
       ┌───────┼───────────┐
       ▼       ▼           ▼
    FOLLOWUP  ADVANCE     CLOSE


3. Evidence over generic encouragement
Every evaluation is designed to be grounded in the candidate's actual response.
Candidate Answer
       │
       ▼
   Evaluation
       │
       ├──── Score
       ├──── Strengths
       ├──── Gaps
       └──── Evidence
                │
                ▼
       Grounding Validation
                │
                ▼
         Final Evaluation


🔄 Interview Workflow
#chatgpt-mermaid-_r_oo_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-_r_oo_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_oo_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_oo_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_oo_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-_r_oo_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-_r_oo_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-_r_oo_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-_r_oo_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-_r_oo_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-_r_oo_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_oo_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_oo_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-_r_oo_ p{margin:0;}#chatgpt-mermaid-_r_oo_ defs [id$="-barbEnd"]{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_oo_ g.stateGroup text{fill:rgb(31, 78, 148);stroke:none;font-size:10px;}#chatgpt-mermaid-_r_oo_ g.stateGroup text{fill:rgb(237, 237, 237);stroke:none;font-size:10px;}#chatgpt-mermaid-_r_oo_ g.stateGroup .state-title{font-weight:bolder;fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ g.stateGroup rect{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_oo_ g.stateGroup line{stroke:rgb(175, 175, 175);stroke-width:1;}#chatgpt-mermaid-_r_oo_ .transition{stroke:rgb(175, 175, 175);stroke-width:1;fill:none;}#chatgpt-mermaid-_r_oo_ .stateGroup .composit{fill:transparent;border-bottom:1px;}#chatgpt-mermaid-_r_oo_ .stateGroup .alt-composit{fill:#e0e0e0;border-bottom:1px;}#chatgpt-mermaid-_r_oo_ .state-note{stroke:rgb(58, 132, 63);fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_oo_ .state-note text{fill:rgb(237, 237, 237);stroke:none;font-size:10px;}#chatgpt-mermaid-_r_oo_ .stateLabel .box{stroke:none;stroke-width:0;fill:rgb(9, 23, 44);opacity:0.5;}#chatgpt-mermaid-_r_oo_ .edgeLabel .label rect{fill:rgb(9, 23, 44);opacity:0.5;}#chatgpt-mermaid-_r_oo_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_oo_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-_r_oo_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_oo_ .edgeLabel .label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ .label div .edgeLabel{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ .stateLabel text{fill:rgb(237, 237, 237);font-size:10px;font-weight:bold;}#chatgpt-mermaid-_r_oo_ .node circle.state-start{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_oo_ .node .fork-join{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_oo_ .node circle.state-end{fill:rgb(31, 78, 148);stroke:transparent;stroke-width:1.5;}#chatgpt-mermaid-_r_oo_ .end-state-inner{fill:transparent;stroke-width:1.5;}#chatgpt-mermaid-_r_oo_ .node rect{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_oo_ .node polygon{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_oo_ [id$="-barbEnd"]{fill:rgb(175, 175, 175);}#chatgpt-mermaid-_r_oo_ .statediagram-cluster rect{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_oo_ .cluster-label,#chatgpt-mermaid-_r_oo_ .nodeLabel{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ .statediagram-cluster rect.outer{rx:5px;ry:5px;}#chatgpt-mermaid-_r_oo_ .statediagram-state .divider{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_oo_ .statediagram-state .title-state{rx:5px;ry:5px;}#chatgpt-mermaid-_r_oo_ .statediagram-cluster.statediagram-cluster .inner{fill:transparent;}#chatgpt-mermaid-_r_oo_ .statediagram-cluster.statediagram-cluster-alt .inner{fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_oo_ .statediagram-cluster .inner{rx:0;ry:0;}#chatgpt-mermaid-_r_oo_ .statediagram-state rect.basic{rx:5px;ry:5px;}#chatgpt-mermaid-_r_oo_ .statediagram-state rect.divider{stroke-dasharray:10,10;fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_oo_ .note-edge{stroke-dasharray:5;}#chatgpt-mermaid-_r_oo_ .statediagram-note rect{fill:rgb(48, 48, 48);stroke:rgb(58, 132, 63);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-_r_oo_ .statediagram-note rect{fill:rgb(48, 48, 48);stroke:rgb(58, 132, 63);stroke-width:1px;rx:0;ry:0;}#chatgpt-mermaid-_r_oo_ .statediagram-note text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ .statediagram-note .nodeLabel{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ .statediagram .edgeLabel{color:red;}#chatgpt-mermaid-_r_oo_ [id$="-dependencyStart"],#chatgpt-mermaid-_r_oo_ [id$="-dependencyEnd"]{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);stroke-width:1;}#chatgpt-mermaid-_r_oo_ .statediagramTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_oo_ [data-look="neo"].statediagram-cluster rect{fill:rgb(9, 23, 44);stroke:url(#chatgpt-mermaid-_r_oo_-gradient);stroke-width:1;}#chatgpt-mermaid-_r_oo_ [data-look="neo"].statediagram-cluster rect.outer{rx:5px;ry:5px;filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_oo_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_oo_ [data-look="neo"].node rect,#chatgpt-mermaid-_r_oo_ [data-look="neo"].cluster rect,#chatgpt-mermaid-_r_oo_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-_r_oo_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_oo_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-_r_oo_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-_r_oo_-gradient);stroke-width:1px;}#chatgpt-mermaid-_r_oo_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_oo_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-_r_oo_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-_r_oo_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_oo_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-_r_oo_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-_r_oo_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_oo_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-_r_oo_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_oo_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}SESSION_CREATEDROLE_ANALYSISBLUEPRINT_GENERATIONINTERVIEW_READYASK_PRIMARYWAITING_FOR_ANSWEREVALUATEFOLLOW_UPNEXT_PRIMARYCLOSEREPORT_GENERATIONCOMPLETED





🧩 Role → Interview Pipeline
#chatgpt-mermaid-_r_p6_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-_r_p6_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_p6_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_p6_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_p6_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-_r_p6_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-_r_p6_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-_r_p6_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-_r_p6_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-_r_p6_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-_r_p6_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_p6_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_p6_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-_r_p6_ p{margin:0;}#chatgpt-mermaid-_r_p6_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-_r_p6_ .label text,#chatgpt-mermaid-_r_p6_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ .node rect,#chatgpt-mermaid-_r_p6_ .node circle,#chatgpt-mermaid-_r_p6_ .node ellipse,#chatgpt-mermaid-_r_p6_ .node polygon,#chatgpt-mermaid-_r_p6_ .node path{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_p6_ .rough-node .label text,#chatgpt-mermaid-_r_p6_ .node .label text,#chatgpt-mermaid-_r_p6_ .image-shape .label,#chatgpt-mermaid-_r_p6_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-_r_p6_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-_r_p6_ .rough-node .label,#chatgpt-mermaid-_r_p6_ .node .label,#chatgpt-mermaid-_r_p6_ .image-shape .label,#chatgpt-mermaid-_r_p6_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-_r_p6_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-_r_p6_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_p6_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-_r_p6_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-_r_p6_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-_r_p6_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_p6_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-_r_p6_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_p6_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-_r_p6_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-_r_p6_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-_r_p6_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_p6_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-_r_p6_ .icon-shape,#chatgpt-mermaid-_r_p6_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_p6_ .icon-shape p,#chatgpt-mermaid-_r_p6_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-_r_p6_ .icon-shape .label rect,#chatgpt-mermaid-_r_p6_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_p6_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-_r_p6_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-_r_p6_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_p6_ [data-look="neo"].node rect,#chatgpt-mermaid-_r_p6_ [data-look="neo"].cluster rect,#chatgpt-mermaid-_r_p6_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-_r_p6_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_p6_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-_r_p6_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-_r_p6_-gradient);stroke-width:1px;}#chatgpt-mermaid-_r_p6_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_p6_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-_r_p6_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-_r_p6_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_p6_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-_r_p6_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-_r_p6_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_p6_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-_r_p6_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_p6_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_p6_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_p6_ .node tspan[font-weight="normal"],#chatgpt-mermaid-_r_p6_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-_r_p6_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-width:1px;}#chatgpt-mermaid-_r_p6_ .node rect,#chatgpt-mermaid-_r_p6_ .node circle,#chatgpt-mermaid-_r_p6_ .node ellipse,#chatgpt-mermaid-_r_p6_ .node polygon,#chatgpt-mermaid-_r_p6_ .node path{fill:rgb(0, 40, 77);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-_r_p6_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-_r_p6_ .node.mermaid-decision .label-container{fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-dasharray:2,2;}#chatgpt-mermaid-_r_p6_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-_r_p6_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_p6_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Job DescriptionRole AnalyzerRoleProfileInterview Blueprint GeneratorInterviewBlueprintConversation OrchestratorPrimary QuestionCandidate AnswerEvaluation EngineDecisionFollow-upNext QuestionCloseFinal ReportEvidence incompleteEvidence sufficientInterview complete





🧠 Prompt Engineering Architecture
Prompt engineering is treated as an auditable engineering component rather than scattered prompt strings inside application code.
                    Prompt Registry
                          │
             ┌────────────┼────────────┐
             │            │            │
             ▼            ▼            ▼
        Interviewer   Evaluator     Report
          Prompts       Prompts      Prompts
             │            │            │
             ▼            ▼            ▼
          Persona      Rubric       Summary
          Role         Evidence      Context
          Context      Scoring       Scores


Prompt Strategies
Zero-Shot
The evaluator receives:
- role
- competency
- rubric
- constraints
- candidate answer
without demonstrations.
Few-Shot
The evaluator additionally receives curated examples showing how candidate evidence maps to evaluation scores.
The project is designed to make zero-shot vs few-shot behavior measurable rather than treating prompt changes as subjective improvements.
🧪 Evaluation Architecture
The project includes a repeatable evaluation harness for measuring prompt and model behavior.
#chatgpt-mermaid-_r_pq_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-_r_pq_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_pq_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_pq_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_pq_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-_r_pq_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-_r_pq_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-_r_pq_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-_r_pq_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-_r_pq_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-_r_pq_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_pq_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_pq_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-_r_pq_ p{margin:0;}#chatgpt-mermaid-_r_pq_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-_r_pq_ .label text,#chatgpt-mermaid-_r_pq_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ .node rect,#chatgpt-mermaid-_r_pq_ .node circle,#chatgpt-mermaid-_r_pq_ .node ellipse,#chatgpt-mermaid-_r_pq_ .node polygon,#chatgpt-mermaid-_r_pq_ .node path{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_pq_ .rough-node .label text,#chatgpt-mermaid-_r_pq_ .node .label text,#chatgpt-mermaid-_r_pq_ .image-shape .label,#chatgpt-mermaid-_r_pq_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-_r_pq_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-_r_pq_ .rough-node .label,#chatgpt-mermaid-_r_pq_ .node .label,#chatgpt-mermaid-_r_pq_ .image-shape .label,#chatgpt-mermaid-_r_pq_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-_r_pq_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-_r_pq_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_pq_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-_r_pq_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-_r_pq_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-_r_pq_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_pq_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-_r_pq_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_pq_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-_r_pq_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-_r_pq_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-_r_pq_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_pq_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-_r_pq_ .icon-shape,#chatgpt-mermaid-_r_pq_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_pq_ .icon-shape p,#chatgpt-mermaid-_r_pq_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-_r_pq_ .icon-shape .label rect,#chatgpt-mermaid-_r_pq_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_pq_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-_r_pq_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-_r_pq_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_pq_ [data-look="neo"].node rect,#chatgpt-mermaid-_r_pq_ [data-look="neo"].cluster rect,#chatgpt-mermaid-_r_pq_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-_r_pq_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_pq_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-_r_pq_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-_r_pq_-gradient);stroke-width:1px;}#chatgpt-mermaid-_r_pq_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_pq_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-_r_pq_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-_r_pq_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_pq_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-_r_pq_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-_r_pq_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_pq_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-_r_pq_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_pq_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_pq_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_pq_ .node tspan[font-weight="normal"],#chatgpt-mermaid-_r_pq_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-_r_pq_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-width:1px;}#chatgpt-mermaid-_r_pq_ .node rect,#chatgpt-mermaid-_r_pq_ .node circle,#chatgpt-mermaid-_r_pq_ .node ellipse,#chatgpt-mermaid-_r_pq_ .node polygon,#chatgpt-mermaid-_r_pq_ .node path{fill:rgb(0, 40, 77);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-_r_pq_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-_r_pq_ .node.mermaid-decision .label-container{fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-dasharray:2,2;}#chatgpt-mermaid-_r_pq_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-_r_pq_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_pq_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}Versioned BenchmarkDatasetBenchmark RunnerZero-ShotFew-ShotMetrics EngineEvaluation ResultsRegression ThresholdsPass?ApprovedRegression DetectedYesNo





Planned evaluation dimensions include:
- schema validity
- evaluator agreement
- follow-up relevance
- question-to-competency mapping
- evidence grounding
- unsupported evidence rate
- prompt consistency
- latency
- regression detection
🗄️ Data Architecture
#chatgpt-mermaid-_r_q3_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-_r_q3_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_q3_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_q3_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_q3_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-_r_q3_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-_r_q3_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-_r_q3_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-_r_q3_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-_r_q3_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-_r_q3_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-_r_q3_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_q3_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_q3_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-_r_q3_ p{margin:0;}#chatgpt-mermaid-_r_q3_ .entityBox{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_q3_ .relationshipLabelBox{fill:rgb(48, 48, 48);opacity:0.7;background-color:rgb(48, 48, 48);}#chatgpt-mermaid-_r_q3_ .relationshipLabelBox rect{opacity:0.5;}#chatgpt-mermaid-_r_q3_ .labelBkg{background-color:rgba(48, 48, 48, 0.5);}#chatgpt-mermaid-_r_q3_ .edgeLabel{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-_r_q3_ .edgeLabel .label rect{fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_q3_ .edgeLabel .label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_q3_ .edgeLabel .label{fill:rgb(31, 78, 148);font-size:14px;}#chatgpt-mermaid-_r_q3_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_q3_ .edge-pattern-dashed{stroke-dasharray:8,8;}#chatgpt-mermaid-_r_q3_ .node rect,#chatgpt-mermaid-_r_q3_ .node circle,#chatgpt-mermaid-_r_q3_ .node ellipse,#chatgpt-mermaid-_r_q3_ .node polygon{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_q3_ .relationshipLine{stroke:rgb(175, 175, 175);stroke-width:1px;fill:none;}#chatgpt-mermaid-_r_q3_ .marker{fill:none!important;stroke:rgb(175, 175, 175)!important;stroke-width:1;}#chatgpt-mermaid-_r_q3_ [data-look=neo].labelBkg{background-color:rgba(48, 48, 48, 0.5);}#chatgpt-mermaid-_r_q3_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_q3_ [data-look="neo"].node rect,#chatgpt-mermaid-_r_q3_ [data-look="neo"].cluster rect,#chatgpt-mermaid-_r_q3_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-_r_q3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_q3_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-_r_q3_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-_r_q3_-gradient);stroke-width:1px;}#chatgpt-mermaid-_r_q3_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_q3_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-_r_q3_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-_r_q3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_q3_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-_r_q3_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-_r_q3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_q3_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-_r_q3_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_q3_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}USERSuuididPKstringemailstringpassword_hashdatetimecreated_atSESSIONSuuididPKuuiduser_idFKstringrolestringstatusjsonbconfigdatetimestarted_atdatetimecompleted_atTURNSuuididPKuuidsession_idFKintturn_notextinterviewer_texttextcandidate_textstringinput_modedatetimecreated_atEVALUATIONSuuididPKuuidturn_idFKintscorejsonbevidencejsonbstrengthsjsonbgapsjsonbflagsstringevaluator_variantLLM_CALLSuuididPKuuidsession_idFKstringproviderstringmodelintlatency_msintinput_tokensintoutput_tokensbooleanschema_validEVALUATION_RUN_CASESuuididPKstringdataset_versionstringcase_idjsonbresultbooleanpassedPROMPT_VERSIONSuuididPKstringnamestringversionstringcontent_hashstringmodelcreatescontainsproducesrecordsevaluatesused_by





🎙️ Voice Architecture
#chatgpt-mermaid-_r_qc_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-_r_qc_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_qc_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-_r_qc_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-_r_qc_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-_r_qc_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-_r_qc_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-_r_qc_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-_r_qc_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-_r_qc_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-_r_qc_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_qc_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_qc_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-_r_qc_ p{margin:0;}#chatgpt-mermaid-_r_qc_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-_r_qc_ .label text,#chatgpt-mermaid-_r_qc_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ .node rect,#chatgpt-mermaid-_r_qc_ .node circle,#chatgpt-mermaid-_r_qc_ .node ellipse,#chatgpt-mermaid-_r_qc_ .node polygon,#chatgpt-mermaid-_r_qc_ .node path{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-_r_qc_ .rough-node .label text,#chatgpt-mermaid-_r_qc_ .node .label text,#chatgpt-mermaid-_r_qc_ .image-shape .label,#chatgpt-mermaid-_r_qc_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-_r_qc_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-_r_qc_ .rough-node .label,#chatgpt-mermaid-_r_qc_ .node .label,#chatgpt-mermaid-_r_qc_ .image-shape .label,#chatgpt-mermaid-_r_qc_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-_r_qc_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-_r_qc_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_qc_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-_r_qc_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-_r_qc_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-_r_qc_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_qc_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-_r_qc_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_qc_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-_r_qc_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-_r_qc_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-_r_qc_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-_r_qc_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-_r_qc_ .icon-shape,#chatgpt-mermaid-_r_qc_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-_r_qc_ .icon-shape p,#chatgpt-mermaid-_r_qc_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-_r_qc_ .icon-shape .label rect,#chatgpt-mermaid-_r_qc_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-_r_qc_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-_r_qc_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-_r_qc_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-_r_qc_ [data-look="neo"].node rect,#chatgpt-mermaid-_r_qc_ [data-look="neo"].cluster rect,#chatgpt-mermaid-_r_qc_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-_r_qc_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_qc_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-_r_qc_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-_r_qc_-gradient);stroke-width:1px;}#chatgpt-mermaid-_r_qc_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_qc_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-_r_qc_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-_r_qc_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_qc_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-_r_qc_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-_r_qc_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_qc_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-_r_qc_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-_r_qc_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_qc_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(153, 206, 255);}#chatgpt-mermaid-_r_qc_ .node tspan[font-weight="normal"],#chatgpt-mermaid-_r_qc_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-_r_qc_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-width:1px;}#chatgpt-mermaid-_r_qc_ .node rect,#chatgpt-mermaid-_r_qc_ .node circle,#chatgpt-mermaid-_r_qc_ .node ellipse,#chatgpt-mermaid-_r_qc_ .node polygon,#chatgpt-mermaid-_r_qc_ .node path{fill:rgb(0, 40, 77);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-_r_qc_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-_r_qc_ .node.mermaid-decision .label-container{fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-dasharray:2,2;}#chatgpt-mermaid-_r_qc_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-_r_qc_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-_r_qc_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}🎤 CandidateBrowserWeb Speech APISpeechRecognitionMediaRecorderFallbackServer STTFallbackFastAPIConversation EngineWeb Speech APIspeechSynthesis





Primary voice path
- Browser SpeechRecognition
- Browser speechSynthesis
Fallback
- MediaRecorder
- POST /voice/transcribe
- configured speech-to-text provider
Audio is not persisted by the application.
🛠️ Technology Stack
Backend
Technology	Purpose
Python ≥ 3.12	Core application language
FastAPI	REST API
Uvicorn	ASGI server
Pydantic v2	Validation and structured outputs
SQLAlchemy 2.0 Async	Database access
asyncpg	PostgreSQL driver
Alembic	Database migrations
PostgreSQL 16	Persistence and analytics
OpenAI SDK	LLM provider
Anthropic SDK	Alternative LLM provider
httpx	HTTP communication
tenacity	Retry handling
PyYAML	Prompt configuration
Jinja2	Prompt templating
PyJWT	JWT authentication
bcrypt	Password hashing
rapidfuzz	Evidence grounding
structlog	Structured logging
pandas / NumPy	Evaluation analysis
scikit-learn	Evaluation metrics
pytest	Testing
ruff	Linting/formatting
mypy	Static type checking
Frontend
Technology	Purpose
React 18	UI framework
TypeScript	Type-safe frontend development
Vite	Frontend tooling
Tailwind CSS	Styling
React Router	Routing
TanStack Query	Server state
React Context + Hooks	Client state
Recharts	Analytics visualizations
React Hook Form	Form handling
Zod	Client-side validation
Web Speech API	Browser STT/TTS
MediaRecorder	Voice fallback
Vitest	Frontend testing
React Testing Library	Component testing
Infrastructure
Technology	Purpose
Docker	Containerization
Docker Compose	Local multi-service environment
GitHub Actions	CI
Git/GitHub	Source control
Makefile	Development commands
🧠 Technical Highlights
Structured LLM workflows
LLM outputs are validated through structured schemas before being consumed by downstream components.
Deterministic orchestration
The LLM generates content, while application logic controls state and workflow.
Evidence-grounded evaluation
Scores are tied to candidate evidence rather than generic model-generated encouragement.
Prompt experimentation
Zero-shot and few-shot evaluator strategies provide a measurable framework for prompt experimentation.
Provider abstraction
The application is designed around an internal LLM gateway rather than coupling business logic directly to a provider SDK.
Reproducibility
Prompt versions, model IDs, rubric versions and dataset versions can be recorded alongside evaluation results.