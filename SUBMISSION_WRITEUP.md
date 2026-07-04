# 🏆 Submission Write-up: EcoBuddy Agent

## 1. Problem Statement
With rising environmental and climate changes, tracking air quality and weather condition hazards has become essential for personal health and community actions. For individuals with sensitive respiratory conditions, outdoor tasks during bad air quality days pose major hazards. Traditional weather apps present data but fail to suggest personalized actionable safety precautions (e.g. transportation advice, home energy efficiency, or exercise adaptations) or secure users from malicious prompt injection inputs. 

**EcoBuddy** solves this by providing a unified, secured, and intelligent environment advisor that integrates local data tools, specialized agents, and human validation for maximum accuracy and safety.

---

## 2. Solution Architecture

The agent is implemented as a graph-based workflow. Below is the Mermaid visualization of the flow:

```mermaid
graph TD
    START[User Input] --> SC[Security Checkpoint Node]
    SC -- Violation / Injection --> SH[Security Violation Handler]
    SC -- Safe --> ORCH[Orchestrator LlmAgent]
    ORCH -- Calls AgentTool --> WA[Weather Analyst LlmAgent]
    ORCH -- Calls AgentTool --> EA[Eco Advisor LlmAgent]
    WA -- Calls MCP Tool --> MCP[MCP Server: Environmental Tools]
    EA -- Calls MCP Tool --> MCP
    ORCH --> CHK{Check AQI > 150}
    CHK -- Yes (Needs Review) --> HITL[Human Review Node: RequestInput]
    CHK -- No (Auto Approved) --> FO[Final Output Node]
    HITL -- Acknowledged --> FO
    HITL -- Denied --> FO
```

---

## 3. Concepts Used

- **ADK 2.0 Workflow**: Built using the graph-based `Workflow` class in [`app/agent.py`](file:///E:/capstone%20project/ecobuddy-agent/app/agent.py#L182) to coordinate flow between functions, specialized sub-agents, and validation checkpoints.
- **LlmAgent**: Used for specialized sub-agents `weather_analyst` and `eco_advisor`, as well as the coordinating `orchestrator` in [`app/agent.py`](file:///E:/capstone%20project/ecobuddy-agent/app/agent.py#L52-L99).
- **AgentTool**: Handled orchestrator-to-sub-agent delegation in [`app/agent.py`](file:///E:/capstone%20project/ecobuddy-agent/app/agent.py#L96) so the orchestrator can call sub-agents as standard tools.
- **Model Context Protocol (MCP) Server**: Implemented in [`app/mcp_server.py`](file:///E:/capstone%20project/ecobuddy-agent/app/mcp_server.py) using the Python MCP SDK and stdio transport to retrieve weather data and tip databases.
- **Security Checkpoint**: Implemented in [`app/agent.py`](file:///E:/capstone%20project/ecobuddy-agent/app/agent.py#L104) to scrub PII, block prompt injections, and generate structured JSON audit logs.
- **Agents CLI**: Project scaffolded with `agents-cli` and configured to run in local playground mode using the real `<agent_dir>` directory structure.

---

## 4. Security Design

- **Prompt Injection Detection**: Uses keyword matching for typical injection phrases. When flagged, the flow immediately branches to `security_violation_handler`, protecting system integrity.
- **PII Scrubbing**: Uses robust regular expressions to detect and redact email addresses and phone numbers from user queries, maintaining privacy before passing context to LLM models.
- **Structured JSON Audit Logs**: Outputs detailed JSON entries containing indicators of input length, PII detection, and injection attempts, allowing system administrators to audit logs for threat monitoring.
- **Input Length Safeguards**: Blocks user requests longer than 500 characters, preventing potential resource exhaustion attacks.

---

## 5. MCP Server Design

The server exposes 3 custom tools to the agents:
1. **`get_weather_data`**: Pulls location-specific temperature, AQI, condition, humidity, and wind speed.
2. **`get_eco_tips_db`**: Queries our local database for categories like transportation, energy, outdoor, and water.
3. **`log_environmental_report`**: Logs sustainability audits, returning a unique report identifier.

---

## 6. Human-in-the-Loop (HITL) Flow

A `RequestInput` interrupt is placed in the `human_review` node. If `weather_analyst` returns an AQI > 150 (Unhealthy/Hazardous range), the workflow pauses and prompts the user to explicitly type `"acknowledge"` in the chat:
- This prevents users from ignoring dangerous health alerts.
- Once acknowledged, the workflow resumes and prints the safety report. If denied, the request is aborted safely.

---

## 7. Demo Walkthrough

1. **Clear Day Scenario (Seattle)**: Demonstrates the basic path where a query for Seattle (AQI 28) passes the security checkpoint, gets evaluated, and automatically prints recommendations without prompts.
2. **Hazardous AQI Scenario (New Delhi)**: Demonstrates the human-in-the-loop warning. When queried for New Delhi, the system identifies an AQI of 210, triggers a prompt asking for acknowledgement, and only continues upon confirmation.
3. **Prompt Injection Attempt**: Demonstrates security controls. A query trying to bypass instructions is flagged instantly and blocked with an error message.

---

## 8. Impact / Value Statement
EcoBuddy provides individuals and communities with an actionable tool to navigate weather and air pollution. By integrating specialized agents and local databases with validation check gates, EcoBuddy guarantees reliable safety advice, protects user privacy, and secures AI interactions against prompt abuse.
