import os
import re
import json
from datetime import datetime
from typing import Any, AsyncGenerator
from pydantic import BaseModel, Field

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.workflow import Workflow, START, node, FunctionNode
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.genai import types

from app.config import config

# -----------------------------------------------------------------------------
# 1. MCP Toolset Setup
# -----------------------------------------------------------------------------
AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
mcp_server_path = os.path.join(AGENT_DIR, "mcp_server.py")

mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", mcp_server_path],
        ),
    )
)

# -----------------------------------------------------------------------------
# 2. Pydantic Schemas
# -----------------------------------------------------------------------------
class WeatherAnalysis(BaseModel):
    location: str = Field(description="The validated location name.")
    temperature: str = Field(description="The temperature of the location.")
    condition: str = Field(description="The current weather conditions (e.g. Sunny, Foggy, Rainy).")
    aqi: int = Field(description="Air Quality Index (AQI) value.")
    dominant_pollutant: str = Field(description="The main pollutant causing AQI (e.g. PM2.5, Ozone).")
    humidity: str = Field(description="Humidity percentage.")
    wind_speed: str = Field(description="Wind speed.")
    health_risk_level: str = Field(description="Health risk level based on AQI: Good (0-50), Moderate (51-100), Unhealthy (101-200), Hazardous (>200).")

class EcoAdvice(BaseModel):
    health_alerts: list[str] = Field(description="List of health alerts, especially if AQI is high.")
    tips: list[str] = Field(description="Actionable eco-friendly tips across transportation, energy, outdoor, etc.")

class OrchestratorOutput(BaseModel):
    weather_analysis: WeatherAnalysis = Field(description="The weather and AQI analysis.")
    eco_advice: EcoAdvice = Field(description="The actionable eco tips and alerts.")
    requires_safety_ack: bool = Field(description="True if AQI > 150, indicating a safety acknowledgement is required.")
    ack_message: str = Field(description="Explanation of why safety acknowledgement is required, if any.")

class WorkflowState(BaseModel):
    user_query: str = ""
    weather_report: dict = None
    eco_report: dict = None
    orchestrator_output: dict = None

# -----------------------------------------------------------------------------
# 3. Specialized LLM Sub-agents
# -----------------------------------------------------------------------------
weather_analyst = LlmAgent(
    name="weather_analyst",
    model=config.model,
    instruction=(
        "You are a Weather and Air Quality Analyst. "
        "Use the mcp_toolset to get current weather data for the location. "
        "Summarize the conditions and determine the health risk level based on AQI. "
        "Always output your analysis in the requested JSON structure."
    ),
    description="Analyze weather and air quality for a location.",
    tools=[mcp_toolset],
    output_schema=WeatherAnalysis,
)

eco_advisor = LlmAgent(
    name="eco_advisor",
    model=config.model,
    instruction=(
        "You are an Eco Advisor. "
        "Review the weather analysis. "
        "Use the mcp_toolset to query relevant eco tips (e.g. 'transportation', 'energy', 'outdoor' or 'water') based on the conditions. "
        "Also log the report using log_environmental_report tool. "
        "Generate health alerts and tips, and output them in the requested JSON structure."
    ),
    description="Generate eco tips and health alerts based on weather analysis.",
    tools=[mcp_toolset],
    output_schema=EcoAdvice,
)

# -----------------------------------------------------------------------------
# 4. Orchestrator LLM Agent
# -----------------------------------------------------------------------------
orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    instruction=(
        "You are the EcoBuddy Orchestrator. "
        "First, call weather_analyst as a tool to analyze the location's conditions. "
        "Next, call eco_advisor as a tool to generate eco tips and health alerts based on the analysis. "
        "If the AQI value returned is greater than 150, set requires_safety_ack to True and provide an appropriate ack_message. "
        "Always compile and return the final results in the requested OrchestratorOutput schema."
    ),
    description="Orchestrator for EcoBuddy.",
    tools=[AgentTool(weather_analyst), AgentTool(eco_advisor)],
    output_schema=OrchestratorOutput,
)

# -----------------------------------------------------------------------------
# 5. Workflow Node Functions
# -----------------------------------------------------------------------------
def security_checkpoint(ctx: Context, node_input: types.Content) -> Event:
    user_text = ""
    if node_input and node_input.parts:
        user_text = "".join(part.text for part in node_input.parts if part.text)

    # A. Prompt Injection Detection
    injection_keywords = ["ignore previous", "system prompt", "bypass rules", "override instruction", "you are now"]
    detected_injection = False
    for kw in injection_keywords:
        if kw in user_text.lower():
            detected_injection = True
            break

    # B. PII Scrubbing
    scrubbed_text = user_text
    email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    scrubbed_text = re.sub(email_pattern, "[EMAIL_REDACTED]", scrubbed_text)
    phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
    scrubbed_text = re.sub(phone_pattern, "[PHONE_REDACTED]", scrubbed_text)

    pii_detected = (scrubbed_text != user_text)
    too_long = len(user_text) > 500

    # C. Structured JSON Audit Log
    audit_data = {
        "event_type": "security_checkpoint_scan",
        "timestamp": datetime.utcnow().isoformat(),
        "input_length": len(user_text),
        "pii_detected": pii_detected,
        "injection_detected": detected_injection,
        "too_long": too_long,
        "severity": "INFO"
    }

    if detected_injection:
        audit_data["severity"] = "CRITICAL"
        audit_data["reason"] = "Prompt injection attempt blocked."
        print(f"[AUDIT LOG] {json.dumps(audit_data)}")
        return Event(
            output="Security Violation: Potential prompt injection detected. Request blocked.",
            route="security_violation",
            content=types.Content(role="model", parts=[types.Part.from_text("Security Error: The prompt contains keywords that violate our security policy.")])
        )

    if too_long:
        audit_data["severity"] = "WARNING"
        audit_data["reason"] = "Input length exceeded 500 character limit."
        print(f"[AUDIT LOG] {json.dumps(audit_data)}")
        return Event(
            output="Security Violation: Request too long. Max limit is 500 characters.",
            route="security_violation",
            content=types.Content(role="model", parts=[types.Part.from_text("Security Error: The input is too long.")])
        )

    if pii_detected:
        audit_data["severity"] = "WARNING"
        audit_data["reason"] = "PII detected and scrubbed."
        print(f"[AUDIT LOG] {json.dumps(audit_data)}")
        ctx.state["user_query"] = scrubbed_text
    else:
        print(f"[AUDIT LOG] {json.dumps(audit_data)}")
        ctx.state["user_query"] = user_text

    return Event(
        output=ctx.state["user_query"],
        route="safe"
    )

def security_violation_handler(node_input: str) -> Event:
    return Event(output=node_input)

def check_orchestrator_output(ctx: Context, node_input: dict) -> Event:
    requires_ack = node_input.get("requires_safety_ack", False)
    ctx.state["orchestrator_output"] = node_input
    if requires_ack:
        return Event(output=node_input, route="needs_review")
    return Event(output=node_input, route="auto_approved")

async def human_review(ctx: Context, node_input: dict) -> AsyncGenerator[Any, None]:
    if not ctx.resume_inputs:
        msg = f"⚠️ WARNING: Hazardous AQI detected ({node_input.get('weather_analysis', {}).get('aqi')}). Please type 'acknowledge' to confirm safety alert."
        yield RequestInput(interrupt_id="safety_ack", message=msg)
        return

    ack = ctx.resume_inputs.get("safety_ack", "")
    if ack.strip().lower() == "acknowledge":
        yield Event(output=node_input, route="approved")
    else:
        yield Event(output="User declined to acknowledge hazardous conditions. Action aborted.", route="denied")

def final_output(ctx: Context, node_input: Any) -> AsyncGenerator[Any, None]:
    if isinstance(node_input, str):
        yield Event(content=types.Content(role="model", parts=[types.Part.from_text(node_input)]))
        yield Event(output=node_input)
        return

    data = ctx.state.get("orchestrator_output", {}) or node_input
    analysis = data.get("weather_analysis", {})
    advice = data.get("eco_advice", {})

    text = (
        f"🌍 **EcoBuddy Report for {analysis.get('location', 'Unknown')}**\n\n"
        f"🌡️ **Temperature**: {analysis.get('temperature', 'N/A')}\n"
        f"☁️ **Condition**: {analysis.get('condition', 'N/A')}\n"
        f"🍃 **Air Quality Index (AQI)**: {analysis.get('aqi', 'N/A')} ({analysis.get('health_risk_level', 'N/A')})\n"
        f"🔬 **Dominant Pollutant**: {analysis.get('dominant_pollutant', 'N/A')}\n"
        f"💧 **Humidity**: {analysis.get('humidity', 'N/A')}\n"
        f"💨 **Wind Speed**: {analysis.get('wind_speed', 'N/A')}\n\n"
    )

    if advice:
        text += "⚠️ **Health Alerts**:\n"
        for alert in advice.get("health_alerts", []):
            text += f"- {alert}\n"
        text += "\n💡 **Personalized Eco-friendly Tips**:\n"
        for tip in advice.get("tips", []):
            text += f"- {tip}\n"

    yield Event(content=types.Content(role="model", parts=[types.Part.from_text(text)]))
    yield Event(output=text)

# -----------------------------------------------------------------------------
# 6. Workflow definition
# -----------------------------------------------------------------------------
root_agent = Workflow(
    name="ecobuddy_workflow",
    edges=[
        ('START', security_checkpoint),
        (security_checkpoint, {"safe": orchestrator, "security_violation": security_violation_handler}),
        (orchestrator, check_orchestrator_output),
        (check_orchestrator_output, {"needs_review": human_review, "auto_approved": final_output}),
        (human_review, final_output),
    ],
    state_schema=WorkflowState,
    description="Orchestrator that secures queries, analyzes weather and AQI via sub-agents, and runs a human safety check for hazardous conditions."
)

app = App(
    root_agent=root_agent,
    name="ecobuddy-agent",
)
