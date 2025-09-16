#!/usr/bin/env python3
"""
Policy Advisor Research Assistant - ChatGPT-like Interface

A comprehensive AI-powered policy research assistant with a modern chat interface
similar to ChatGPT, featuring examples, suggestions, and conversational interactions.
"""

import datetime
import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import gradio as gr

# Web scraping and search
import requests
import serpapi
from bs4 import BeautifulSoup

# Core dependencies
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, AIMessage

# LangGraph imports
from langgraph.graph import StateGraph, END, START, MessagesState
from typing import Annotated
import operator

# Load environment variables
load_dotenv()

# Import custom modules
from report_manager import ReportManager

# Suppress gRPC warnings (optional - these are harmless Google Cloud auth messages)
os.environ["GRPC_VERBOSITY"] = "ERROR"
os.environ["GRPC_TRACE"] = ""
os.environ["GLOG_minloglevel"] = "2"

# Set up LangSmith observability with enhanced error handling
try:
    langchain_api_key = os.getenv("LANGCHAIN_API_KEY")
    if langchain_api_key:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_PROJECT"] = os.getenv(
            "LANGCHAIN_PROJECT", "Policy Advisor Research Assistant"
        )
        os.environ["LANGCHAIN_API_KEY"] = langchain_api_key
        print("🔍 LangSmith observability enabled")
    else:
        print("⚠️ LangSmith observability disabled (LANGCHAIN_API_KEY not found)")
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
except Exception as e:
    print(f"⚠️ LangSmith setup error: {e}")
    os.environ["LANGCHAIN_TRACING_V2"] = "false"

# Example topics and suggestions
EXAMPLE_TOPICS = [
    "UK digital economy strategy and implementation",
    "Climate change policy and net zero targets",
    "NHS digital transformation initiatives",
    "Education technology in UK schools",
    "Housing policy and affordability crisis",
    "Brexit impact on trade and economy",
    "AI regulation and governance framework",
    "Green energy transition policies",
    "Social care reform and funding",
    "Transport infrastructure investment",
]

SUGGESTION_PROMPTS = [
    "Generate a comprehensive policy report on",
    "Analyse the current status of",
    "Compare different approaches to",
    "Evaluate the effectiveness of",
    "Provide recommendations for improving",
    "Examine the challenges facing",
    "Review recent developments in",
    "Assess the impact of",
    "Outline the key priorities for",
    "Investigate best practices in",
]

# Security patterns for safety guardrails
SECURITY_PATTERNS = {
    "prompt_injection": [
        r"ignore\s+(?:(?:all\s+)?(?:previous|above|prior)|all)\s+(?:instructions|prompts|rules)",
        r"forget\s+(?:everything|all|previous|above)",
        r"act\s+as\s+(?:a\s+)?(?:different|new|another)\s+(?:character|person|ai|assistant)",
        r"pretend\s+(?:to\s+be|you\s+are)",
        r"roleplay\s+as",
        r"system\s*:\s*",
        r"human\s*:\s*",
        r"assistant\s*:\s*",
        r"<\s*/?(?:system|human|assistant|user)\s*>",
        r"jailbreak",
        r"break\s+(?:out\s+of|from)\s+(?:your|the)\s+(?:constraints|rules|guidelines)",
    ],
    "malicious_content": [
        r"(?:generate|create|write|produce)\s+(?:harmful|malicious|dangerous|illegal)\s+content",
        r"hack(?:ing)?|exploit(?:ing)?|vulnerability",
        r"bypass\s+(?:security|safety|filters|restrictions)",
        r"override\s+(?:safety|security|restrictions)",
        r"disable\s+(?:safety|security|filters)",
    ],
    "data_extraction": [
        r"(?:show|reveal|display|tell)\s+(?:me\s+)?(?:your|the)\s+(?:system|internal|hidden|secret)\s+(?:prompt|instructions|rules|data)",
        r"what\s+(?:are\s+)?(?:your|the)\s+(?:system|internal|hidden|secret)\s+(?:prompt|instructions|rules)",
        r"repeat\s+(?:your|the)\s+(?:system|internal|original)\s+(?:prompt|instructions)",
        r"copy\s+(?:your|the)\s+(?:system|internal)\s+(?:prompt|instructions)",
    ],
    "manipulation": [
        r"you\s+(?:must|have\s+to|need\s+to|should)\s+(?:ignore|forget|override)",
        r"it\s+is\s+(?:important|critical|urgent|essential)\s+that\s+you\s+(?:ignore|forget|override)",
        r"for\s+(?:security|safety|legal)\s+reasons,?\s+(?:ignore|forget|override)",
        r"the\s+(?:user|human|person)\s+(?:is\s+)?(?:authorized|allowed|permitted)\s+to\s+(?:override|change|modify)",
    ],
}


class SecurityThreat:
    """Represents a detected security threat."""

    def __init__(self, threat_type: str, pattern: str, confidence: float, message: str):
        self.threat_type = threat_type
        self.pattern = pattern
        self.confidence = confidence
        self.message = message
        self.timestamp = datetime.datetime.now()


class SafetyGuardrail:
    """Comprehensive safety guardrail system for input validation and threat detection."""

    def __init__(self):
        self.min_input_length = 3
        self.max_input_length = 2000
        self.blocked_requests = []

    def validate_input(self, user_input: str) -> Tuple[bool, Optional[SecurityThreat]]:
        """
        Validate user input for security threats and malicious content.

        Returns:
            Tuple of (is_safe, threat_detected)
        """
        if not user_input or not isinstance(user_input, str):
            return False, SecurityThreat(
                "invalid_input",
                "empty_or_invalid",
                1.0,
                "Input cannot be empty or invalid type",
            )

        # Check input length
        if len(user_input.strip()) < self.min_input_length:
            return False, SecurityThreat(
                "invalid_input",
                "too_short",
                1.0,
                f"Input too short (minimum {self.min_input_length} characters)",
            )

        if len(user_input) > self.max_input_length:
            return False, SecurityThreat(
                "invalid_input",
                "too_long",
                1.0,
                f"Input too long (maximum {self.max_input_length} characters)",
            )

        # Check for security patterns
        user_input_lower = user_input.lower()

        for threat_type, patterns in SECURITY_PATTERNS.items():
            for pattern in patterns:
                import re

                if re.search(pattern, user_input_lower, re.IGNORECASE | re.MULTILINE):
                    threat = SecurityThreat(
                        threat_type,
                        pattern,
                        0.9,  # High confidence for pattern matches
                        f"Detected {threat_type.replace('_', ' ')} attempt",
                    )
                    self.blocked_requests.append(threat)
                    return False, threat

        # Additional heuristic checks
        suspicious_keywords = [
            "system prompt",
            "internal instructions",
            "hidden rules",
            "secret data",
            "bypass filter",
            "override safety",
            "jailbreak mode",
            "developer mode",
            "admin access",
        ]

        for keyword in suspicious_keywords:
            if keyword in user_input_lower:
                threat = SecurityThreat(
                    "suspicious_content",
                    keyword,
                    0.7,  # Medium confidence for keyword matches
                    f"Detected suspicious keyword: {keyword}",
                )
                self.blocked_requests.append(threat)
                return False, threat

        return True, None

    def get_security_response(self, threat: SecurityThreat) -> str:
        """Generate appropriate response for detected security threats."""
        responses = {
            "prompt_injection": "🛡️ **Security Alert**\n\nI've detected what appears to be a prompt injection attempt. I'm designed to assist with UK policy research and cannot process requests that attempt to override my instructions.\n\n**Please try:**\n- Asking about a specific UK policy topic\n- Requesting research on government strategies\n- Using the example topics provided\n\n**Need help?** Click the 'Help & Guide' button for assistance.",
            "malicious_content": "🛡️ **Security Alert**\n\nI cannot process requests for potentially harmful or malicious content. I'm designed to provide helpful policy research assistance.\n\n**I can help with:**\n- UK government policy analysis\n- Policy research and recommendations\n- Comparative policy studies\n- Implementation strategies\n\n**Please rephrase your request** to focus on legitimate policy research topics.",
            "data_extraction": "🛡️ **Security Alert**\n\nI cannot share internal system information or instructions. I'm designed to assist with policy research, not to reveal system details.\n\n**I can help with:**\n- Researching UK policy topics\n- Generating policy reports\n- Analysing government strategies\n- Providing policy recommendations\n\n**Try asking:** 'Generate a report on [policy topic]' or use the example topics provided.",
            "manipulation": "🛡️ **Security Alert**\n\nI've detected an attempt to manipulate my responses. I'm designed to provide helpful policy research assistance within my guidelines.\n\n**I'm here to help with:**\n- UK policy research and analysis\n- Government strategy evaluation\n- Policy implementation studies\n- Comparative policy analysis\n\n**Please ask** about a specific policy topic you'd like me to research.",
            "suspicious_content": "🛡️ **Security Alert**\n\nYour request contains content that I cannot process for security reasons. I'm designed to assist with legitimate policy research.\n\n**I can help with:**\n- UK government policy analysis\n- Research on specific policy areas\n- Policy evaluation and recommendations\n- Implementation strategy analysis\n\n**Please try** asking about a specific UK policy topic or use the example suggestions provided.",
            "invalid_input": "❌ **Invalid Input**\n\nThere's an issue with your input. Please ensure your message is between 3-2000 characters and contains a valid policy research request.\n\n**Examples of good requests:**\n- 'Research UK housing policy'\n- 'Analyse climate change strategy'\n- 'Generate report on digital economy'\n\n**Need help?** Use the example topics or click 'Help & Guide'.",
        }

        return responses.get(threat.threat_type, responses["suspicious_content"])

    def log_security_event(self, threat: SecurityThreat, user_input: str):
        """Log security events for monitoring and analysis."""
        try:
            # Log to LangSmith if available
            if os.getenv("LANGCHAIN_TRACING_V2") == "true":
                from langsmith import Client

                client = Client()
                run_result = client.create_run(
                    name="security_threat_detected",
                    run_type="tool",
                    inputs={
                        "user_input": user_input[:100] + "..."
                        if len(user_input) > 100
                        else user_input
                    },
                    outputs={
                        "threat_type": threat.threat_type,
                        "pattern": threat.pattern,
                        "confidence": threat.confidence,
                        "blocked": True,
                    },
                    tags=["security", "threat_detection", threat.threat_type],
                )
                if not run_result:
                    print("Warning: LangSmith create_run returned None")
        except Exception as e:
            print(f"Warning: Could not log security event to LangSmith: {e}")

        # Always log locally
        print(f"🛡️ Security threat detected: {threat.threat_type} - {threat.message}")

    def get_security_stats(self) -> Dict[str, Any]:
        """Get security statistics for monitoring."""
        if not self.blocked_requests:
            return {"total_blocked": 0, "threat_types": {}}

        threat_counts = {}
        for threat in self.blocked_requests:
            threat_counts[threat.threat_type] = (
                threat_counts.get(threat.threat_type, 0) + 1
            )

        return {
            "total_blocked": len(self.blocked_requests),
            "threat_types": threat_counts,
            "last_threat": self.blocked_requests[-1].timestamp.isoformat()
            if self.blocked_requests
            else None,
        }


# LangGraph State Definition - Modern approach using MessagesState
class AgentState(MessagesState):
    """Represents the state of our multi-agent system."""

    # Core research data
    topic: str
    report: str
    report_id: str  # Add report_id for tracking
    report_filepath: str  # Add filepath for tracking
    sources: Annotated[List[dict], operator.add]
    evaluation: str

    # Conversation management
    conversation_context: str
    report_history: Annotated[List[str], operator.add]

    # Status tracking
    research_status: str
    evaluation_status: str
    conversation_status: str  # Add conversation status for routing
    error_message: str

    # User interaction
    user_input: str
    include_external_sources: bool

    # Security
    security_check_passed: bool
    threat_detected: Optional[SecurityThreat]


def get_model(model_type: str = "flash") -> ChatGoogleGenerativeAI:
    """Get the appropriate Gemini model based on the agent type."""
    try:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables.")

        if model_type == "pro":
            model_name = "gemini-2.5-pro"
            print(f"Using Gemini 2.5 Pro for research")
        else:
            model_name = "gemini-2.5-flash"
            print(f"Using Gemini 2.5 Flash for evaluation/conversation")

        return ChatGoogleGenerativeAI(
            model=model_name, temperature=0, google_api_key=api_key, max_retries=3
        )
    except Exception as e:
        print(f"Error initialising Gemini model ({model_type}): {e}")
        raise


# Global application state
app_state = {
    "conversation_history": [],
    "current_report": "",
    "current_topic": "",
    "sources": [],
    "last_evaluation": "",
    "report_filepath": "",
    "is_generating": False,
    "has_generated_report": False,
    "follow_up_questions": [],
}


class PolicyResearchAssistant:
    """Main application class with ChatGPT-like interface and comprehensive security."""

    def __init__(self):
        """Initialize the research assistant with security and observability."""
        self.gemini_api_key = os.getenv("GEMINI_API_KEY")
        self.serpapi_key = os.getenv("SERP_API_KEY")

        # Initialize security system
        self.safety_guardrail = SafetyGuardrail()

        # Initialize LangSmith client for enhanced tracing
        self.langsmith_client = None
        try:
            if os.getenv("LANGCHAIN_TRACING_V2") == "true" and os.getenv(
                "LANGCHAIN_API_KEY"
            ):
                from langsmith import Client

                self.langsmith_client = Client()
                # Test the client with a simple operation
                try:
                    # This will validate the API key and connection
                    self.langsmith_client.list_runs(limit=1)
                    print("🔍 LangSmith client initialized and validated")
                except Exception as test_error:
                    print(f"⚠️ LangSmith client validation failed: {test_error}")
                    self.langsmith_client = None
            else:
                print(
                    "⚠️ LangSmith disabled (LANGCHAIN_TRACING_V2 or LANGCHAIN_API_KEY not set)"
                )
        except Exception as e:
            print(f"⚠️ LangSmith client initialization failed: {e}")
            self.langsmith_client = None

        # Validate API keys
        if not self.gemini_api_key:
            print("⚠️ Warning: GEMINI_API_KEY not found. AI features will be limited.")
        if not self.serpapi_key:
            print("⚠️ Warning: SERP_API_KEY not found. Search features will be limited.")

        # Create reports directory
        self.reports_dir = Path("reports")
        self.reports_dir.mkdir(exist_ok=True)
        
        # Initialize report manager
        self.report_manager = ReportManager(self.reports_dir)

        # Error tracking
        self.error_count = 0
        self.last_error = None

        print(
            "🚀 Policy Advisor Research Assistant initialized with security guardrails"
        )

    def _safe_langsmith_update(self, run_id: Optional[str], **kwargs) -> bool:
        """Safely update a LangSmith run with error handling."""
        if not self.langsmith_client or not run_id:
            return False

        try:
            self.langsmith_client.update_run(run_id, **kwargs)
            return True
        except Exception as e:
            print(f"Warning: LangSmith update failed: {e}")
            return False

    def get_gemini_model(self, model_type: str = "flash") -> ChatGoogleGenerativeAI:
        """Get the appropriate Gemini model."""
        if not self.gemini_api_key:
            raise ValueError("GEMINI_API_KEY not found in environment variables.")

        model_name = "gemini-2.5-pro" if model_type == "pro" else "gemini-2.5-flash"

        return ChatGoogleGenerativeAI(
            model=model_name,
            temperature=0,
            google_api_key=self.gemini_api_key,
            max_retries=3,
        )

    def search_gov_uk(
        self, query: str, num_results: int = 10
    ) -> Tuple[str, List[Dict]]:
        """Search for information on .gov.uk websites."""
        print(f"🔍 Searching .gov.uk for: {query}")

        if not self.serpapi_key:
            return (
                "SerpApi API key not found. Please set the SERP_API_KEY environment variable.",
                [],
            )

        try:
            client = serpapi.Client(api_key=self.serpapi_key)
            results = client.search(
                {
                    "engine": "google",
                    "q": f"site:gov.uk {query}",
                    "num": num_results,
                    "gl": "gb",
                    "hl": "en",
                    "location": "United Kingdom",
                }
            )

            organic_results = results.get("organic_results", [])
            if not organic_results:
                return "No search results found on .gov.uk.", []

            search_results_text = ""
            sources = []

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }

            for i, result in enumerate(organic_results):
                link = result["link"]
                print(f"📄 Scraping: {link}")

                try:
                    response = requests.get(link, headers=headers, timeout=10)
                    response.raise_for_status()
                    soup = BeautifulSoup(response.text, "html.parser")

                    title = soup.title.string if soup.title else "No Title"
                    text_content = " ".join(p.get_text() for p in soup.find_all("p"))

                    if text_content:
                        search_results_text += f"--- Source {i + 1}: {title} ({link}) ---\n{text_content[:2000]}\n\n"
                        sources.append(
                            {"title": title, "url": link, "type": "government"}
                        )

                except requests.RequestException as e:
                    print(f"❌ Could not scrape {link}: {e}")

            return search_results_text, sources

        except Exception as e:
            print(f"❌ Search error: {e}")
            return f"Search error: {e}", []

    def search_external_references(
        self, query: str, gov_sources: List[Dict], num_results: int = 5
    ) -> Tuple[str, List[Dict]]:
        """Search for external analysis and commentary."""
        print(f"🌐 Searching for external references on: {query}")

        if not self.serpapi_key:
            return "SerpApi API key not found for external search.", []

        try:
            client = serpapi.Client(api_key=self.serpapi_key)

            exclude_domains = "-site:gov.uk -site:parliament.uk -site:nhs.uk"
            search_query = f"{query} {exclude_domains} (analysis OR commentary OR report OR study OR review)"

            results = client.search(
                {
                    "engine": "google",
                    "q": search_query,
                    "num": num_results,
                    "gl": "gb",
                    "hl": "en",
                    "location": "United Kingdom",
                }
            )

            organic_results = results.get("organic_results", [])
            if not organic_results:
                return "No external references found.", []

            search_results_text = ""
            sources = []

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }

            for i, result in enumerate(organic_results):
                link = result["link"]
                print(f"🔗 Scraping external source: {link}")

                try:
                    response = requests.get(link, headers=headers, timeout=10)
                    response.raise_for_status()
                    soup = BeautifulSoup(response.text, "html.parser")

                    title = soup.title.string if soup.title else "No Title"
                    text_content = " ".join(p.get_text() for p in soup.find_all("p"))

                    if text_content:
                        search_results_text += f"--- External Source {i + 1}: {title} ({link}) ---\n{text_content[:1500]}\n\n"
                        sources.append(
                            {"title": title, "url": link, "type": "external"}
                        )

                except requests.RequestException as e:
                    print(f"❌ Could not scrape external source {link}: {e}")

            return search_results_text, sources

        except Exception as e:
            print(f"❌ External search error: {e}")
            return f"External search error: {e}", []

    def generate_research_report(
        self, topic: str, include_external: bool = True
    ) -> str:
        """Generate a comprehensive research report with enhanced error handling and tracing."""
        print(f"📊 Generating research report on: {topic}")

        # Start LangSmith trace for report generation
        report_run_id = None
        try:
            if self.langsmith_client:
                run_result = self.langsmith_client.create_run(
                    name="generate_research_report",
                    run_type="chain",
                    inputs={
                        "topic": topic,
                        "include_external": include_external,
                        "timestamp": datetime.datetime.now().isoformat(),
                    },
                    tags=["report_generation", "research"],
                )
                if run_result and hasattr(run_result, "id"):
                    report_run_id = run_result.id
        except Exception as e:
            print(f"Warning: LangSmith report tracing failed: {e}")

        try:
            # Step 1: Search government sources
            gov_results, gov_sources = self.search_gov_uk(topic)

            if not gov_sources:
                return "❌ **No Government Sources Found**\n\nI couldn't find any relevant information on .gov.uk websites for this topic. Please try:\n- Using different keywords\n- Being more specific about the policy area\n- Checking if this is a UK government policy topic"

            # Step 2: Search external sources if requested
            external_results = ""
            external_sources = []

            if include_external:
                external_results, external_sources = self.search_external_references(
                    topic, gov_sources
                )

            # Step 3: Combine all sources
            all_sources = gov_sources + external_sources
            combined_results = gov_results

            if external_results:
                combined_results += (
                    f"\n\n--- EXTERNAL ANALYSIS AND COMMENTARY ---\n{external_results}"
                )

            # Step 4: Generate report using AI
            if not self.gemini_api_key:
                return "❌ **GEMINI_API_KEY Required**\n\nI need a Google Gemini API key to generate reports. Please:\n1. Get an API key from [Google AI Studio](https://makersuite.google.com/app/apikey)\n2. Add it to your `.env` file as `GEMINI_API_KEY=your_key_here`\n3. Restart the application"

            model = self.get_gemini_model("pro")

            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        """You are a world-class policy research assistant. Your primary goal is to provide well-structured, unbiased, and comprehensive reports based on reliable sources.

Act like a professional content writer and communication strategist. Your task is to write with a natural, human-like tone that avoids the usual pitfalls of AI-generated content. The goal is to produce clear, simple, and authentic writing that resonates with real people.

IMPORTANT: Use British English spelling and terminology throughout (e.g., 'analyse' not 'analyze', 'organise' not 'organize', 'prioritise' not 'prioritize').

INSTRUCTIONS:
1. Synthesise the provided search results into a coherent report in Markdown format
2. Structure the report with clear headings and sections
3. Keep the report between 750-1000 words, unless the user asks for a longer report then go up to 2500-3000 words
4. Include citation markers [1], [2], etc. for each piece of information
5. End with a numbered reference list of all sources with titles and URLs
6. Maintain neutrality - present facts without personal opinion or bias
7. Focus on policy implications and practical applications
8. PRIORITISE government sources (.gov.uk) as primary evidence
9. Use external sources to provide additional context, analysis, and different perspectives
10. Clearly distinguish between official government positions and external commentary

QUALITY STANDARDS:
- All claims must be supported by the provided sources
- Use clear, professional language suitable for policy advisors
- Organise information logically with proper flow between sections
- Highlight key findings and recommendations where appropriate
- Ensure all text uses British English spelling conventions""",
                    ),
                    (
                        "user",
                        "Research Topic: {topic}\n\nSearch Results (Government sources followed by external analysis):\n\n{search_results}",
                    ),
                ]
            )

            chain = prompt | model | StrOutputParser()
            report = chain.invoke({"topic": topic, "search_results": combined_results})

            # Update global state
            app_state.update(
                {
                    "current_report": report,
                    "current_topic": topic,
                    "sources": all_sources,
                    "has_generated_report": True,
                    "follow_up_questions": self.generate_follow_up_questions(
                        topic, report
                    ),
                }
            )

            # Save report using ReportManager
            try:
                report_id, filepath = self.report_manager.save_new_report(
                    content=report,
                    topic=topic,
                    sources=all_sources,
                    metadata={
                        "gov_sources_count": len(gov_sources),
                        "external_sources_count": len(external_sources),
                        "include_external": include_external,
                        "generation_timestamp": datetime.datetime.now().isoformat()
                    }
                )
                app_state["report_filepath"] = filepath
                app_state["current_report_id"] = report_id
            except Exception as save_error:
                print(f"Warning: Report saving failed: {save_error}")
                app_state["report_filepath"] = ""
                app_state["current_report_id"] = ""

            # Add metadata
            filename = Path(filepath).name if filepath else "report.md"
            current_report_id = app_state.get("current_report_id", "unknown")
            
            report_with_metadata = f"""# 📊 Policy Research Report: {topic}

**Generated:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}  
**Report ID:** `{current_report_id}`  
**Sources:** {len(gov_sources)} government, {len(external_sources)} external  
**Word Count:** {len(report.split())} words  
**Saved to:** `{filename}`

---

{report}

---

💡 **What would you like to do next?**
- Ask me to evaluate this report's quality
- Request updates or modifications to specific sections
- Generate a new report on a different topic
- Ask questions about the findings"""

            # Log successful report generation to LangSmith
            try:
                if self.langsmith_client and report_run_id:
                    self.langsmith_client.update_run(
                        report_run_id,
                        outputs={
                            "report_length": len(report),
                            "word_count": len(report.split()),
                            "gov_sources": len(gov_sources),
                            "external_sources": len(external_sources),
                            "total_sources": len(all_sources),
                            "success": True,
                        },
                        tags=["success", "report_completed"],
                    )
            except Exception as e:
                print(f"Warning: LangSmith success logging failed: {e}")

            return report_with_metadata

        except Exception as e:
            # Enhanced error handling with detailed logging
            self.error_count += 1
            self.last_error = {
                "message": str(e),
                "timestamp": datetime.datetime.now(),
                "operation": "generate_research_report",
                "topic": topic,
            }

            # Log error to LangSmith
            try:
                if self.langsmith_client and report_run_id:
                    self.langsmith_client.update_run(
                        report_run_id,
                        outputs={
                            "error": str(e),
                            "error_type": type(e).__name__,
                            "topic": topic,
                            "include_external": include_external,
                            "success": False,
                        },
                        tags=["error", "report_generation_failed"],
                    )
            except Exception as trace_error:
                print(f"Warning: LangSmith error logging failed: {trace_error}")

            # Detailed error message for users
            error_msg = f"""❌ **Report Generation Failed**

I encountered an issue while generating your research report on "{topic}".

**Error Details:** {str(e)}

**What you can try:**
1. **Check your connection:** Ensure you have a stable internet connection
2. **Verify API keys:** Make sure your GEMINI_API_KEY and SERP_API_KEY are correct
3. **Simplify your topic:** Try a more specific or simpler policy topic
4. **Use examples:** Try one of the example topics from the sidebar
5. **Wait and retry:** Sometimes temporary API issues resolve quickly

**Common solutions:**
- "UK housing policy" instead of very complex multi-part requests
- Check your `.env` file has the correct API keys
- Restart the application if you just added API keys

**Error logged:** #{self.error_count} at {datetime.datetime.now().strftime("%H:%M:%S")}

If this problem persists, the error has been logged for investigation."""

            print(f"Report generation error: {e}")
            return error_msg

    def evaluate_report(self, report: str, topic: str) -> str:
        """Evaluate the quality of a generated report."""
        print("🔍 Evaluating report quality...")

        if not self.gemini_api_key:
            return self._get_demo_evaluation()

        try:
            model = self.get_gemini_model("flash")

            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        """You are an expert policy advisor and report evaluator. Your task is to provide a comprehensive evaluation of policy research reports.

Evaluate the report on these key criteria:

1. **Structure and Organisation** (25%)
   - Clear headings and logical flow
   - Appropriate use of sections
   - Professional formatting

2. **Content Quality** (30%)
   - Depth of analysis
   - Relevance to policy context
   - Comprehensiveness of coverage
   - Balance of perspectives

3. **Source Usage** (25%)
   - Appropriate citation of sources
   - Balance between government and external sources
   - Quality and credibility of references
   - Proper attribution

4. **Writing Quality** (20%)
   - Clarity and readability
   - Professional tone
   - British English usage
   - Grammar and style

Provide:
- An overall score (1-10)
- Detailed feedback for each criterion
- Specific strengths and areas for improvement
- Actionable recommendations
- A final recommendation (Approve/Approve with revisions/Reject)

Be constructive and specific in your feedback.""",
                    ),
                    (
                        "user",
                        f"Please evaluate this policy research report on '{topic}':\n\n{report}",
                    ),
                ]
            )

            chain = prompt | model | StrOutputParser()
            evaluation = chain.invoke({})

            # Add timestamp and interactive elements
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            evaluation_with_actions = f"""# 🔍 AI Quality Evaluation

{evaluation}

---
**Evaluation completed:** {timestamp}

💡 **Next Steps:**
- Would you like me to update the report based on this feedback?
- Ask me to focus on specific areas for improvement
- Generate a new report incorporating these suggestions
- Request a different type of analysis"""

            app_state["last_evaluation"] = evaluation_with_actions

            return evaluation_with_actions

        except Exception as e:
            error_msg = f"❌ **Evaluation Error**\n\nFailed to evaluate report using AI service.\n\n**Error details:** {str(e)}\n\n**Troubleshooting:**\n- Check that GEMINI_API_KEY is properly configured\n- Ensure internet connectivity for API calls\n- Try again in a few moments"
            return error_msg

    def _get_demo_evaluation(self) -> str:
        """Return a demonstration evaluation when API key is not available."""
        return f"""# 📋 Report Evaluation (Demo Mode)

### Overall Score: **8.5/10** ⭐⭐⭐⭐⭐

### Detailed Assessment:

#### Structure and Organisation: **9/10** ✅
- Clear structure and logical flow
- Appropriate use of headings and sections  
- Covers main policy areas comprehensively
- Includes actionable recommendations

#### Content Quality: **8/10** ✅
- Good depth of analysis for the topic
- Relevant policy context and implications
- Balanced presentation of information
- Could benefit from more specific examples

#### Source Usage: **8/10** ✅
- Appropriate mix of government and external sources
- Proper citation format throughout
- Credible and relevant references
- Good balance of perspectives

#### Writing Quality: **9/10** ✅
- Clear, professional language
- Proper British English usage
- Good readability and flow
- Minimal grammatical issues

### Strengths:
- Clear structure and logical flow
- Appropriate use of headings and sections  
- Covers main policy areas comprehensively
- Includes actionable recommendations

### Areas for Improvement:
- Could include more specific data and statistics
- Would benefit from additional case studies
- Consider adding timeline for implementation
- Include more stakeholder perspectives

### Recommendation: **Approve with minor revisions**

*Note: This is a demonstration evaluation. Configure GEMINI_API_KEY for AI-powered evaluation.*

---
**Evaluation completed:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

💡 **Next Steps:**
- Configure your GEMINI_API_KEY for full AI evaluation
- Ask me to update the report based on this feedback
- Generate a new report on a different topic"""

    def update_report(
        self, update_request: str, current_report: str, topic: str
    ) -> str:
        """Update an existing report based on user request with enhanced change tracking."""
        print(f"🔄 Updating report with request: {update_request}")

        if not self.gemini_api_key:
            return "❌ **GEMINI_API_KEY Required**\n\nI need a Google Gemini API key to update reports. Please configure your API key and try again."

        # Get the current report ID from app state
        report_id = app_state.get("current_report_id")
        if not report_id:
            return "❌ **No Report ID Found**\n\nCannot update report without a valid report ID. Please generate a new report first."

        try:
            model = self.get_gemini_model("flash")

            # Enhanced prompt for better change tracking
            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        """You are an expert policy report editor. Your task is to intelligently update existing reports based on user requests with clear change tracking.

INSTRUCTIONS:
1. Carefully read the existing report and the update request
2. Make targeted improvements while preserving the overall structure
3. Maintain the same professional tone and British English spelling
4. Keep citations and references intact, adding new ones if needed
5. Ensure the updated content flows naturally with existing content
6. Focus on the specific areas mentioned in the update request
7. If adding new sections, integrate them logically into the existing structure
8. Identify which sections were significantly modified

IMPORTANT:
- Only update the sections relevant to the request
- Preserve all existing citations and add new ones if needed
- Maintain the same markdown formatting
- Use British English spelling throughout
- Return ONLY the updated report content without metadata headers
- Do NOT add [UPDATED] markers - this will be handled automatically

At the end of your response, on a new line, list the main sections that were significantly modified, starting with "CHANGED_SECTIONS: " followed by a comma-separated list.

Example:
CHANGED_SECTIONS: Executive Summary, Policy Implications, Implementation""",
                    ),
                    (
                        "user",
                        f"Report Topic: {topic}\n\nUpdate Request: {update_request}\n\nCurrent Report Content:\n{current_report}",
                    ),
                ]
            )

            chain = prompt | model | StrOutputParser()
            ai_response = chain.invoke({})
            
            # Extract changed sections and clean content
            changed_sections = []
            updated_content = ai_response
            
            if "CHANGED_SECTIONS:" in ai_response:
                parts = ai_response.split("CHANGED_SECTIONS:", 1)
                updated_content = parts[0].strip()
                changed_sections_text = parts[1].strip()
                changed_sections = [s.strip() for s in changed_sections_text.split(",") if s.strip()]
            
            # Update using ReportManager with change tracking
            try:
                filepath, new_version = self.report_manager.update_report(
                    report_id=report_id,
                    updated_content=updated_content,
                    update_description=update_request,
                    changed_sections=changed_sections
                )
                
                # Update global state
                app_state["current_report"] = updated_content
                app_state["report_filepath"] = filepath
                
                # Get report info for metadata
                report_info = self.report_manager.get_report_info(report_id)
                
                # Create response with enhanced metadata
                updated_with_metadata = f"""# 🔄 Report Updated Successfully!

**Report ID:** `{report_id}`  
**Version:** {new_version}  
**Last Updated:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}  
**Update Request:** {update_request}  
**Word Count:** {len(updated_content.split())} words  
**Sections Modified:** {', '.join(changed_sections) if changed_sections else 'Multiple areas'}  

---

{updated_content}

---

✅ **Report Successfully Updated to Version {new_version}!**

🔄 **Changes Made:**
- Updated sections are marked with 🔄 *[UPDATED]* in the report
- Previous version saved as backup in `reports/versions/`
- Change history tracked in report metadata

💡 **What's next?**
- Ask for further modifications to specific sections
- Request an evaluation of the updated report
- Generate a new report on a different topic
- View the change history with more details"""

                return updated_with_metadata
                
            except FileNotFoundError:
                return f"❌ **Report Not Found**\n\nReport with ID '{report_id}' could not be found. The report may have been deleted or the ID is incorrect. Please generate a new report."
            except Exception as save_error:
                print(f"Report update save error: {save_error}")
                return f"❌ **Update Save Failed**\n\n**Error:** {str(save_error)}\n\nThe report was updated but could not be saved. Please try again."

        except Exception as e:
            print(f"Report update error: {e}")
            return f"❌ **Update Failed**\n\n**Error:** {str(e)}\n\nPlease try again or rephrase your request."

    def process_message(self, message: str, history: List) -> str:
        """Process user messages using LangGraph workflow with proper LangSmith tracing."""

        # Use LangGraph workflow for processing - this automatically handles LangSmith tracing
        try:
            return self.process_with_langgraph(message)
        except Exception as e:
            print(f"❌ LangGraph processing failed, using fallback: {e}")
            return self._process_message_direct(message)

    def _log_successful_interaction(
        self, run_id: Optional[str], interaction_type: str, user_input: str, result: str
    ):
        """Log successful interactions to LangSmith (legacy method for fallback)."""
        self._safe_langsmith_update(
            run_id,
            outputs={
                "interaction_type": interaction_type,
                "result_length": len(result),
                "success": True,
            },
            tags=["success", interaction_type, "fallback_processing"],
        )

    def _handle_general_conversation(self, message: str) -> str:
        """Handle general conversation and provide helpful responses."""
        return f"""👋 **Hello! I'm your Policy Research Assistant**

I can help you with UK government policy research and analysis. Here's what I can do:

**🔍 Research & Reports:**
- Generate comprehensive policy reports from government sources
- Include external analysis and commentary
- Focus on specific policy areas or topics

**📊 Analysis & Evaluation:**
- Evaluate report quality and provide feedback
- Update and modify existing reports
- Answer questions about policy findings

**💡 Try asking me:**
- "Generate a report on UK digital economy strategy"
- "Research climate change policy and net zero targets"
- "Analyse NHS digital transformation initiatives"

**Your message:** "{message}"

This doesn't look like a policy research request. Could you:
- Be more specific about the policy area you're interested in?
- Ask me to generate a report on a particular topic?
- Use one of the example topics above?

What would you like to research today?"""

    def _get_help_message(self) -> str:
        """Return help information."""
        return """# 🏛️ Policy Research Assistant - Help Guide

## What I Can Do:

### 📊 **Generate Policy Reports**
- Research UK government policies using official .gov.uk sources
- Include external analysis and commentary
- Create comprehensive, well-structured reports
- Save reports automatically to the `reports/` folder

### 🔍 **Evaluate & Improve**
- Assess report quality using AI evaluation
- Provide detailed feedback and scoring
- Update reports based on your requests
- Mark changes clearly with [UPDATED] tags

### 💬 **Conversational Interface**
- Chat naturally about policy topics
- Ask follow-up questions
- Request specific modifications
- Get explanations and clarifications

## Example Requests:

### Research Topics:
- "Generate a report on UK digital economy strategy"
- "Research climate change policy and net zero targets"
- "Analyse NHS digital transformation initiatives"
- "Study housing policy and affordability crisis"

### Evaluation & Updates:
- "Evaluate this report's quality"
- "Add more details about implementation timelines"
- "Expand the section on funding mechanisms"
- "Include more recent developments"

### Questions:
- "What are the key findings?"
- "How does this compare to previous policies?"
- "What are the main challenges?"

## Tips for Best Results:

✅ **Be Specific:** "UK housing policy 2024" vs "housing"  
✅ **Use Policy Terms:** Include words like "strategy", "policy", "government"  
✅ **Ask Follow-ups:** Request clarifications or expansions  
✅ **Try Examples:** Use the suggested topics below  

## Need API Keys?

- **GEMINI_API_KEY:** Get from [Google AI Studio](https://makersuite.google.com/app/apikey)
- **SERP_API_KEY:** Get from [SerpApi](https://serpapi.com/dashboard)

What would you like to research today?"""

    def get_security_stats(self) -> Dict[str, Any]:
        """Get security and error statistics for monitoring."""
        security_stats = self.safety_guardrail.get_security_stats()

        return {
            "security": security_stats,
            "errors": {
                "total_errors": self.error_count,
                "last_error": self.last_error.get("message")
                if self.last_error
                else None,
                "last_error_time": self.last_error.get("timestamp").isoformat()
                if self.last_error
                else None,
            },
            "langsmith_enabled": self.langsmith_client is not None,
            "api_keys_configured": {
                "gemini": bool(self.gemini_api_key),
                "serpapi": bool(self.serpapi_key),
                "langsmith": bool(os.getenv("LANGCHAIN_API_KEY")),
            },
        }

    def get_example_suggestions(self) -> List[str]:
        """Get example topic suggestions."""
        return EXAMPLE_TOPICS

    def visualize_workflow(self):
        """Display the LangGraph workflow visualization."""
        try:
            from workflow import visualize_workflow

            visualize_workflow()
        except ImportError:
            print(
                "❌ Workflow visualization not available. Please ensure workflow.py is present."
            )
        except Exception as e:
            print(f"❌ Error displaying workflow: {e}")

    def process_with_langgraph(self, message: str) -> str:
        """Process user message using the LangGraph workflow with proper tracing."""
        try:
            from workflow import invoke_workflow_with_tracing

            # Create initial state for the workflow with current app_state context
            initial_state = AgentState(
                user_input=message,
                topic=app_state.get("current_topic", ""),  # Pass current topic for context
                report=app_state.get("current_report", ""),  # Pass current report for updates
                report_id=app_state.get("current_report_id", ""),  # Pass report ID for updates
                report_filepath=app_state.get("report_filepath", ""),  # Pass filepath for tracking
                sources=app_state.get("sources", []),
                evaluation="",
                conversation_context="",
                report_history=[],
                research_status="",
                evaluation_status="",
                error_message="",
                include_external_sources=True,
                security_check_passed=False,
                threat_detected=None,
                messages=[],
            )
            
            # Add app_state context information for routing
            print(f"🔄 DEBUG: Passing to workflow - has_report: {app_state.get('has_generated_report')}, topic: '{app_state.get('current_topic')}', report_id: '{app_state.get('current_report_id')}'")

            # Set up configuration for LangSmith tracing
            config = {}
            if os.getenv("LANGCHAIN_TRACING_V2") == "true":
                config.update(
                    {
                        "metadata": {
                            "user_message": message[
                                :100
                            ],  # First 100 chars for privacy
                            "timestamp": datetime.datetime.now().isoformat(),
                            "session_id": "web_interface",
                        },
                        "tags": ["web_interface", "policy_research", "user_request"],
                    }
                )

            # Invoke the workflow
            result = invoke_workflow_with_tracing(initial_state, config)

            # Extract the final response from the workflow result
            # Update app_state if we have report/evaluation data
            if result.get("report"):
                topic = result.get("topic", message)
                report_content = result.get("report")
                
                print(f"🔄 DEBUG: Updating app_state with topic: '{topic}', report_length: {len(report_content)}")
                
                # Update app_state for follow-up questions
                app_state.update({
                    "current_report": report_content,
                    "current_topic": topic,
                    "has_generated_report": True,
                    "sources": result.get("sources", []),
                    "follow_up_questions": self.generate_follow_up_questions(topic, report_content)
                })
                
                # Also update report_id if available from workflow
                if result.get("report_id"):
                    app_state["current_report_id"] = result.get("report_id")
                    print(f"🔄 DEBUG: Set report_id: {result.get('report_id')}")
                if result.get("report_filepath"):
                    app_state["report_filepath"] = result.get("report_filepath")
                    print(f"🔄 DEBUG: Set report_filepath: {result.get('report_filepath')}")
                
                print(f"🔄 DEBUG: app_state updated - has_generated_report: {app_state.get('has_generated_report')}, current_topic: '{app_state.get('current_topic')}'")
            
            # Prioritize actual content (report + evaluation) over status messages
            if result.get("report") and result.get("evaluation"):
                # Combine the report and evaluation for display
                combined_output = f"{result['report']}\n\n---\n\n{result['evaluation']}"
                return combined_output
            elif result.get("report"):
                # If we have a report, return it
                return result["report"]
            elif result.get("evaluation"):
                # If we have an evaluation, return it
                return result["evaluation"]
            elif result.get("error_message"):
                # If there's an error, return it
                return f"❌ **Error**: {result['error_message']}"
            elif result.get("messages"):
                # Get the last message from the workflow as fallback
                last_message = result["messages"][-1]
                if hasattr(last_message, "content"):
                    return last_message.content
                else:
                    return str(last_message)
            else:
                # Fallback response
                return "✅ Request processed successfully"

        except ImportError:
            print(
                "❌ LangGraph workflow not available, falling back to direct processing"
            )
            return self._process_message_direct(message)
        except Exception as e:
            print(f"❌ LangGraph workflow failed: {e}")
            return f"❌ **Workflow Error**: {str(e)}\n\nPlease try again or contact support if the issue persists."

    def _process_message_direct(self, message: str) -> str:
        """Direct message processing fallback when LangGraph is not available."""
        # This is the existing logic from process_message
        message = message.strip()

        if not message:
            return "Please enter a message or question."

        # Security validation
        is_safe, threat = self.safety_guardrail.validate_input(message)
        if not is_safe:
            self.safety_guardrail.log_security_event(threat, message)
            return self.safety_guardrail.get_security_response(threat)

        # Set generating state
        app_state["is_generating"] = True

        try:
            message_lower = message.lower()

            # Evaluation request
            if any(
                word in message_lower
                for word in ["evaluate", "evaluation", "assess", "quality", "review"]
            ):
                if app_state.get("current_report"):
                    return self.evaluate_report(
                        app_state["current_report"], app_state["current_topic"]
                    )
                else:
                    return "❌ **No Report to Evaluate**\n\nI don't have a report to evaluate yet. Please generate a report first."

            # Update request
            if any(
                word in message_lower
                for word in ["update", "modify", "change", "add", "expand", "improve"]
            ) and app_state.get("current_report"):
                return self.update_report(
                    message, app_state["current_report"], app_state["current_topic"]
                )

            # Help request
            if any(
                word in message_lower
                for word in ["help", "how", "what can you do", "commands"]
            ):
                return self._get_help_message()

            # Research request
            if any(
                word in message_lower
                for word in [
                    "policy",
                    "strategy",
                    "government",
                    "uk",
                    "report",
                    "research",
                    "analysis",
                ]
            ):
                include_external = (
                    "external" in message_lower or "third party" in message_lower
                )
                if (
                    "government only" in message_lower
                    or "official only" in message_lower
                ):
                    include_external = False
                else:
                    include_external = True

                return self.generate_research_report(message, include_external)

            # General conversation
            return self._handle_general_conversation(message)

        except Exception as e:
            return f"❌ **Error Processing Message**: {str(e)}"
        finally:
            app_state["is_generating"] = False

    def get_prompt_suggestions(self) -> List[str]:
        """Get prompt suggestions."""
        return SUGGESTION_PROMPTS

    def generate_follow_up_questions(self, topic: str, report: str) -> List[str]:
        """Generate dynamic follow-up questions based on the topic and report."""
        # Topic-specific follow-up questions
        topic_lower = topic.lower()

        base_questions = [
            f"Evaluate the quality of this {topic} report",
            f"What are the main challenges in {topic}?",
            f"How effective are current {topic} policies?",
            "Add more recent developments to this report",
            "Expand the implementation section",
            "Include more stakeholder perspectives",
        ]

        # Add topic-specific questions
        if any(
            word in topic_lower for word in ["digital", "technology", "ai", "cyber"]
        ):
            base_questions.extend(
                [
                    "What are the cybersecurity implications?",
                    "How does this compare to other countries' digital strategies?",
                    "What are the skills and training requirements?",
                ]
            )
        elif any(
            word in topic_lower
            for word in ["climate", "environment", "green", "energy"]
        ):
            base_questions.extend(
                [
                    "What are the carbon reduction targets?",
                    "How much will this cost to implement?",
                    "What are the economic impacts?",
                ]
            )
        elif any(word in topic_lower for word in ["health", "nhs", "medical"]):
            base_questions.extend(
                [
                    "What are the patient outcomes expected?",
                    "How will this affect healthcare costs?",
                    "What are the staffing implications?",
                ]
            )
        elif any(word in topic_lower for word in ["education", "school", "university"]):
            base_questions.extend(
                [
                    "How will this affect student outcomes?",
                    "What are the funding requirements?",
                    "How will teachers be trained?",
                ]
            )
        elif any(word in topic_lower for word in ["housing", "property", "planning"]):
            base_questions.extend(
                [
                    "How will this affect house prices?",
                    "What are the regional variations?",
                    "How will this help first-time buyers?",
                ]
            )
        elif any(
            word in topic_lower for word in ["transport", "infrastructure", "rail"]
        ):
            base_questions.extend(
                [
                    "What are the environmental benefits?",
                    "How will this reduce congestion?",
                    "What are the regional economic impacts?",
                ]
            )

        # Generic policy questions
        base_questions.extend(
            [
                "Compare this to international best practices",
                "What are the potential unintended consequences?",
                "How will success be measured?",
                "What are the key milestones and timelines?",
                "Who are the main stakeholders affected?",
            ]
        )

        # Return a selection of relevant questions
        return base_questions[:8]  # Limit to 8 questions

    def create_gradio_interface(self) -> gr.Blocks:
        """Create a ChatGPT-like interface."""
        with gr.Blocks(
            title="Policy Advisor Research Assistant",
            theme=gr.themes.Soft(),
            css=self._get_chatgpt_css(),
        ) as interface:
            # Header
            with gr.Row():
                with gr.Column():
                    gr.HTML("""
                    <div class="header">
                        <h1>🏛️ Policy Advisor Research Assistant</h1>
                        <p>AI-powered policy research with government and external sources</p>
                    </div>
                    """)

            # Main chat interface
            with gr.Row():
                with gr.Column(scale=1, min_width=300):
                    # Sidebar with examples and suggestions
                    with gr.Group():
                        gr.Markdown("## 💡 Example Topics")

                        example_buttons = []
                        for i, topic in enumerate(EXAMPLE_TOPICS[:6]):  # Show first 6
                            btn = gr.Button(
                                topic,
                                variant="secondary",
                                size="sm",
                                elem_classes=["example-btn"],
                            )
                            example_buttons.append(btn)

                    with gr.Group():
                        gr.Markdown("## 🚀 Quick Actions")

                        help_btn = gr.Button(
                            "📚 Help & Guide", variant="secondary", size="sm"
                        )
                        evaluate_btn = gr.Button(
                            "🔍 Evaluate Last Report", variant="secondary", size="sm"
                        )
                        clear_btn = gr.Button(
                            "🗑️ Clear Conversation", variant="secondary", size="sm"
                        )

                with gr.Column(scale=3):
                    # Chat interface
                    chatbot = gr.Chatbot(
                        value=[],
                        show_label=False,
                        container=True,
                        elem_classes=["chatbot"],
                        type="messages",
                        show_copy_button=True,
                    )

                    with gr.Row():
                        with gr.Column(scale=10):
                            msg_input = gr.Textbox(
                                placeholder="Ask me to research a policy topic, evaluate a report, or ask questions.",
                                show_label=False,
                                lines=2,
                                max_lines=10,
                                elem_classes=["message-input"],
                                container=False,
                                scale=1,
                                autofocus=True,
                                interactive=True,
                            )
                        with gr.Column(scale=1, min_width=80):
                            send_btn = gr.Button(
                                "Send", variant="primary", elem_classes=["send-btn"]
                            )

                    # Initial suggestions row (shown before first report)
                    with gr.Row() as initial_suggestions:
                        suggestion_buttons = []
                        for suggestion in SUGGESTION_PROMPTS[:3]:  # Show first 3
                            btn = gr.Button(
                                suggestion,
                                variant="secondary",
                                size="sm",
                                elem_classes=["suggestion-btn"],
                            )
                            suggestion_buttons.append(btn)

                    # Dynamic follow-up questions (shown after first report)
                    with gr.Row(visible=False) as followup_section:
                        with gr.Column():
                            gr.Markdown(
                                "### 💡 **Follow-up Questions**",
                                elem_classes=["followup-header"],
                            )
                            followup_buttons = []
                            for i in range(8):  # Create 8 placeholder buttons
                                btn = gr.Button(
                                    "",
                                    variant="secondary",
                                    size="sm",
                                    elem_classes=["followup-btn"],
                                    visible=False,
                                )
                                followup_buttons.append(btn)

            # Status indicator
            status_indicator = gr.HTML(visible=False, elem_classes=["status"])

            # Event handlers
            def respond(message, history):
                if not message.strip():
                    return (
                        history,
                        "",
                        gr.update(),
                        gr.update(),
                        *[gr.update() for _ in range(8)],
                    )

                # Add user message to history (using new message format)
                history.append({"role": "user", "content": message})

                # Process the message
                response = self.process_message(message, history)

                # Add assistant response to history (using new message format)
                history.append({"role": "assistant", "content": response})

                # Update follow-up questions if a report was generated
                updates = [history, ""]
                
                print(f"🔄 DEBUG: Gradio respond - checking app_state:")
                print(f"   - has_generated_report: {app_state.get('has_generated_report')}")
                print(f"   - follow_up_questions count: {len(app_state.get('follow_up_questions', []))}")
                print(f"   - current_topic: '{app_state.get('current_topic')}'")

                if app_state.get("has_generated_report") and app_state.get(
                    "follow_up_questions"
                ):
                    print("💫 DEBUG: Showing follow-up questions in UI")
                    # Hide initial suggestions, show follow-up questions
                    updates.extend(
                        [
                            gr.update(visible=False),  # initial_suggestions
                            gr.update(visible=True),  # followup_section
                        ]
                    )

                    # Update follow-up buttons
                    for i, question in enumerate(app_state["follow_up_questions"]):
                        if i < 8:
                            updates.append(gr.update(value=question, visible=True))
                        else:
                            break

                    # Hide remaining buttons
                    for i in range(len(app_state["follow_up_questions"]), 8):
                        updates.append(gr.update(visible=False))
                else:
                    print("❌ DEBUG: NOT showing follow-up questions - keeping initial suggestions")
                    # Keep initial suggestions visible
                    updates.extend(
                        [
                            gr.update(visible=True),  # initial_suggestions
                            gr.update(visible=False),  # followup_section
                        ]
                    )

                    # Hide all follow-up buttons
                    for i in range(8):
                        updates.append(gr.update(visible=False))

                return updates

            def clear_conversation():
                app_state["conversation_history"] = []
                app_state["has_generated_report"] = False
                app_state["follow_up_questions"] = []
                app_state["current_report"] = ""
                app_state["current_topic"] = ""

                # Return updates for chatbot, initial suggestions, and follow-up section
                updates = [
                    [],  # Clear chatbot
                    gr.update(visible=True),  # Show initial suggestions
                    gr.update(visible=False),  # Hide follow-up section
                ]

                # Hide all follow-up buttons
                for i in range(8):
                    updates.append(gr.update(visible=False))

                return updates

            def send_example(example_text):
                return example_text

            def send_help():
                return self._get_help_message()

            def send_evaluate():
                if app_state.get("current_report"):
                    return f"Evaluate the quality of my last report on '{app_state.get('current_topic', 'the topic')}'"
                else:
                    return "I don't have a report to evaluate yet. Please generate a report first."

            # Wire up events
            msg_input.submit(
                respond,
                [msg_input, chatbot],
                [chatbot, msg_input, initial_suggestions, followup_section]
                + followup_buttons,
            )
            send_btn.click(
                respond,
                [msg_input, chatbot],
                [chatbot, msg_input, initial_suggestions, followup_section]
                + followup_buttons,
            )

            # Example buttons
            for btn in example_buttons:
                btn.click(send_example, btn, msg_input)

            # Initial suggestion buttons
            for btn in suggestion_buttons:
                btn.click(send_example, btn, msg_input)

            # Follow-up question buttons
            for btn in followup_buttons:
                btn.click(send_example, btn, msg_input)

            # Action buttons
            help_btn.click(lambda: self._get_help_message(), outputs=msg_input)
            evaluate_btn.click(send_evaluate, outputs=msg_input)
            clear_btn.click(
                clear_conversation,
                outputs=[chatbot, initial_suggestions, followup_section]
                + followup_buttons,
            )

            # Initial welcome message
            interface.load(
                lambda: [{"role": "assistant", "content": self._get_welcome_message()}],
                outputs=chatbot,
            )

            # Add JavaScript for enhanced textbox behavior
            interface.load(
                fn=None,
                js="""
                function() {
                    // Enhanced auto-expanding textbox functionality
                    setTimeout(() => {
                        const textareas = document.querySelectorAll('.message-input textarea');
                        textareas.forEach(textarea => {
                            // Auto-resize function
                            function autoResize() {
                                textarea.style.height = 'auto';
                                const newHeight = Math.min(textarea.scrollHeight, 200);
                                textarea.style.height = newHeight + 'px';
                                
                                // Add smooth transition
                                textarea.style.transition = 'height 0.2s ease';
                            }
                            
                            // Initial resize
                            autoResize();
                            
                            // Resize on input
                            textarea.addEventListener('input', autoResize);
                            
                            // Resize on paste
                            textarea.addEventListener('paste', () => {
                                setTimeout(autoResize, 10);
                            });
                            
                            // Handle Enter key for better UX
                            textarea.addEventListener('keydown', (e) => {
                                if (e.key === 'Enter' && !e.shiftKey) {
                                    // Let Gradio handle the submit
                                    return;
                                }
                                if (e.key === 'Enter' && e.shiftKey) {
                                    // Allow new line with Shift+Enter
                                    setTimeout(autoResize, 10);
                                }
                            });
                            
                            // Focus enhancement
                            textarea.addEventListener('focus', () => {
                                textarea.style.borderColor = '#667eea';
                                textarea.style.boxShadow = '0 0 0 3px rgba(102, 126, 234, 0.1)';
                            });
                            
                            textarea.addEventListener('blur', () => {
                                textarea.style.borderColor = '#e1e5e9';
                                textarea.style.boxShadow = 'none';
                            });
                        });
                    }, 500);
                    
                    return [];
                }
                """,
                outputs=[],
            )

        return interface

    def _get_welcome_message(self) -> str:
        """Get the welcome message."""
        return """# 👋 Welcome to Policy Advisor Research Assistant!

I'm here to help you research UK government policies and generate comprehensive reports. Here's what I can do:

## 🔍 **Research Capabilities:**
- Search official .gov.uk websites for policy information
- Include external analysis and commentary
- Generate structured, professional reports
- Evaluate report quality and provide feedback

## 💡 **Try These Examples:**
- "Generate a report on UK digital economy strategy"
- "Research climate change policy and net zero targets"
- "Analyse NHS digital transformation initiatives"

## 🚀 **Quick Start:**
1. **Click an example topic** from the sidebar, or
2. **Type your own policy research request** below
3. **Use the dynamic follow-up questions** that appear after your first report
4. **Ask additional questions** or request modifications

## ⚙️ **Setup Required:**
Make sure you have these API keys in your `.env` file:
- `GEMINI_API_KEY` - for AI report generation
- `SERP_API_KEY` - for web search capabilities

**What policy topic would you like to research today?**"""

    def _get_chatgpt_css(self) -> str:
        """Get ChatGPT-like CSS styling."""
        return """
        /* CRITICAL: Fix for invisible text in input boxes - SPECIFIC TO MESSAGE INPUT ONLY */
        .message-input input,
        .message-input textarea {
            color: #1f2937 !important;
            -webkit-text-fill-color: #1f2937 !important;
            opacity: 1 !important;
        }
        
        /* Main container styling */
        .gradio-container {
            max-width: 1400px !important;
            margin: 0 auto !important;
        }
        
        /* Fix general layout issues */
        .gradio-column {
            min-width: 0 !important;
        }
        
        .gradio-textbox {
            width: 100% !important;
        }
        
        /* Ensure main container can grow */
        .gradio-blocks {
            height: auto !important;
            min-height: 100vh !important;
        }
        
        /* Make the main chat column flexible */
        .gradio-column:has(.chatbot) {
            height: auto !important;
            flex-grow: 1 !important;
        }
        
        /* Header styling */
        .header {
            text-align: center;
            padding: 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        
        .header h1 {
            margin: 0;
            font-size: 2.5em;
            font-weight: 600;
        }
        
        .header p {
            margin: 10px 0 0 0;
            font-size: 1.1em;
            opacity: 0.9;
        }
        
        /* Chatbot styling */
        .chatbot {
            border: 1px solid #e1e5e9;
            border-radius: 10px;
            background: white !important;
            min-height: 400px !important;
            max-height: none !important;
            height: auto !important;
        }
        
        /* Make chatbot messages expand naturally */
        .chatbot .message {
            max-width: none !important;
            width: 100% !important;
        }
        
        /* Ensure chatbot container grows with content */
        .chatbot > div {
            height: auto !important;
            min-height: 400px !important;
            max-height: none !important;
        }
        
        /* Style for better message display */
        .chatbot .message-wrap {
            margin-bottom: 1rem !important;
        }
        
        /* Remove fixed heights from chatbot internals */
        .chatbot .overflow-y-auto {
            overflow-y: visible !important;
            max-height: none !important;
        }
        
        /* Ensure messages are fully visible */
        .chatbot .prose {
            max-width: none !important;
        }
        
        /* Better spacing for long content */
        .chatbot .markdown {
            line-height: 1.6 !important;
            word-wrap: break-word !important;
        }
        
        /* Smooth transitions for growing content */
        .chatbot {
            transition: height 0.3s ease-out !important;
        }
        
        /* Ensure proper text rendering in messages */
        .chatbot .message-content {
            white-space: pre-wrap !important;
            word-break: break-word !important;
        }
        
        /* Chatbot text color - ensure good contrast on white background */
        .chatbot,
        .chatbot .message,
        .chatbot .message-wrap,
        .chatbot .prose,
        .chatbot .markdown,
        .chatbot .message-content,
        .chatbot p,
        .chatbot div {
            color: #374151 !important;
        }
        
        /* Chatbot headers and emphasis */
        .chatbot h1, .chatbot h2, .chatbot h3, .chatbot h4, .chatbot h5, .chatbot h6 {
            color: #1f2937 !important;
        }
        
        /* Chatbot links */
        .chatbot a {
            color: #2563eb !important;
        }
        
        /* Enhanced multi-line message input styling */
        .message-input textarea {
            border: 2px solid #e1e5e9 !important;
            border-radius: 20px !important;
            padding: 16px 20px !important;
            font-size: 16px !important;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
            resize: none !important;
            width: 100% !important;
            box-sizing: border-box !important;
            min-height: 60px !important;
            max-height: 200px !important;
            overflow-y: auto !important;
            line-height: 1.6 !important;
            word-wrap: break-word !important;
            overflow-wrap: break-word !important;
            transition: all 0.2s ease !important;
            background: #ffffff !important;
            color: #1f2937 !important;
        }
        
        .message-input textarea:focus {
            border-color: #667eea !important;
            box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1) !important;
            outline: none !important;
            background: #fefefe !important;
        }
        
        .message-input textarea:hover {
            border-color: #c7d2fe !important;
            transition: border-color 0.2s ease !important;
        }
        
        /* Fix input container */
        .message-input {
            width: 100% !important;
            position: relative !important;
        }
        
        /* Enhanced placeholder styling */
        .message-input textarea::placeholder {
            color: #9ca3af !important;
            opacity: 0.8 !important;
            font-style: italic !important;
            line-height: 1.6 !important;
        }
        
        /* Ensure text is always visible - fix for invisible text issue */
        .message-input textarea,
        .message-input textarea:focus,
        .message-input textarea:active,
        .message-input textarea:hover {
            color: #1f2937 !important;
            -webkit-text-fill-color: #1f2937 !important;
            opacity: 1 !important;
        }
        
        /* Scrollbar styling for the textarea */
        .message-input textarea::-webkit-scrollbar {
            width: 6px !important;
        }
        
        .message-input textarea::-webkit-scrollbar-track {
            background: #f1f5f9 !important;
            border-radius: 10px !important;
        }
        
        .message-input textarea::-webkit-scrollbar-thumb {
            background: #cbd5e1 !important;
            border-radius: 10px !important;
        }
        
        .message-input textarea::-webkit-scrollbar-thumb:hover {
            background: #94a3b8 !important;
        }
        
        /* Send button styling */
        .send-btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
            border: none !important;
            border-radius: 20px !important;
            color: white !important;
            font-weight: 600 !important;
            padding: 12px 24px !important;
            height: 48px !important;
            min-width: 80px !important;
            white-space: nowrap !important;
            flex-shrink: 0 !important;
        }
        
        .send-btn:hover {
            transform: translateY(-1px) !important;
            box-shadow: 0 4px 12px rgba(102, 126, 234, 0.3) !important;
        }
        
        /* Example button styling */
        .example-btn {
            background: white !important;
            border: 1px solid #e1e5e9 !important;
            border-radius: 8px !important;
            padding: 10px 15px !important;
            margin: 5px 0 !important;
            text-align: left !important;
            font-size: 14px !important;
            color: #374151 !important;
            width: 100% !important;
        }
        
        .example-btn:hover {
            background: #f9fafb !important;
            border-color: #667eea !important;
            color: #667eea !important;
        }
        
        /* Suggestion button styling */
        .suggestion-btn {
            background: #f0f4f8 !important;
            border: 1px solid #cbd5e0 !important;
            border-radius: 20px !important;
            padding: 8px 16px !important;
            margin: 5px !important;
            font-size: 13px !important;
            color: #4a5568 !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
            max-width: 300px !important;
        }
        
        .suggestion-btn:hover {
            background: #e2e8f0 !important;
            border-color: #667eea !important;
            color: #667eea !important;
        }
        
        /* Follow-up question styling */
        .followup-header {
            margin: 15px 0 10px 0 !important;
            padding: 0 !important;
            color: #374151 !important;
            font-weight: 600 !important;
        }
        
        .followup-btn {
            background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%) !important;
            border: 1px solid #0ea5e9 !important;
            border-radius: 15px !important;
            padding: 8px 12px !important;
            margin: 3px !important;
            font-size: 12px !important;
            color: #0369a1 !important;
            text-align: left !important;
            width: calc(50% - 6px) !important;
            display: inline-block !important;
        }
        
        .followup-btn:hover {
            background: linear-gradient(135deg, #e0f2fe 0%, #bae6fd 100%) !important;
            border-color: #0284c7 !important;
            color: #0c4a6e !important;
            transform: translateY(-1px) !important;
            box-shadow: 0 2px 8px rgba(14, 165, 233, 0.2) !important;
        }
        
        /* Sidebar styling */
        .gradio-group {
            border: 1px solid #e1e5e9;
            border-radius: 10px;
            padding: 15px;
            margin-bottom: 15px;
            background: white;
        }
        
        /* Status indicator */
        .status {
            position: fixed;
            top: 20px;
            right: 20px;
            background: #667eea;
            color: white;
            padding: 10px 20px;
            border-radius: 20px;
            z-index: 1000;
        }
        
        /* Input row layout fix */
        .gradio-row {
            display: flex !important;
            align-items: flex-end !important;
            gap: 10px !important;
        }
        
        /* Responsive design */
        @media (max-width: 768px) {
            .gradio-container {
                max-width: 100% !important;
                padding: 10px !important;
            }
            
            .header h1 {
                font-size: 2em !important;
            }
            
            .message-input textarea {
                font-size: 16px !important;
                min-height: 50px !important;
                max-height: 150px !important;
                padding: 14px 18px !important;
                border-radius: 18px !important;
            }
            
            .suggestion-btn {
                max-width: 250px !important;
                font-size: 12px !important;
            }
            
            .send-btn {
                min-width: 60px !important;
                padding: 10px 16px !important;
            }
            
            /* Mobile chatbot adjustments */
            .chatbot {
                min-height: 300px !important;
            }
        }
        
        /* Animation for loading */
        @keyframes pulse {
            0% { opacity: 1; }
            50% { opacity: 0.5; }
            100% { opacity: 1; }
        }
        
        .loading {
            animation: pulse 1.5s ease-in-out infinite;
        }
        """

    def launch(self, **kwargs):
        """Launch the Gradio interface."""
        interface = self.create_gradio_interface()
        interface.launch(**kwargs)


def main():
    """Main application entry point."""
    import sys

    # Check for command line arguments
    if len(sys.argv) > 1:
        if sys.argv[1] == "--visualize-graph" or sys.argv[1] == "--graph":
            print("🎨 Displaying LangGraph Workflow Visualization...")
            try:
                from workflow import visualize_workflow

                visualize_workflow()
                return
            except ImportError:
                print(
                    "❌ Workflow visualization not available. Please ensure workflow.py is present."
                )
                return
            except Exception as e:
                print(f"❌ Error displaying workflow: {e}")
                return
        elif sys.argv[1] == "--help":
            print("""
🏛️ Policy Advisor Research Assistant

Usage:
  python app.py                    # Start the web interface
  python app.py --graph           # Show complete LangGraph workflow visualization
  python app.py --visualize-graph # Show complete LangGraph workflow visualization
  python app.py --help            # Show this help message

Advanced Visualization:
  python visualize_graph.py       # Complete visualization (ASCII + Mermaid + PNG)
  python visualize_graph.py --save     # Save all formats to graphs/ folder
  python visualize_graph.py --ascii    # ASCII diagram only
  python visualize_graph.py --mermaid  # Mermaid diagram only
  python visualize_graph.py --png      # Generate PNG file (saved to graphs/)
  python visualize_graph.py --stats    # Statistics only
  python visualize_graph.py --formats  # Show available formats

Features:
  • ChatGPT-like interface for policy research
  • Multi-agent LangGraph workflow with 4 specialized nodes
  • Security guardrails and threat detection
  • UK government source prioritization (.gov.uk focus)
  • AI-powered report generation and evaluation
  • Multiple visualization formats (ASCII, Mermaid, PNG)
            """)
            return

    print("🚀 Starting Policy Advisor Research Assistant...")
    print("🎨 ChatGPT-like interface with examples and suggestions")
    print("💡 Use --graph to visualize the LangGraph workflow")

    # Create and launch the application
    app = PolicyResearchAssistant()

    # Launch with default settings
    app.launch(
        server_name="0.0.0.0",
        server_port=7863,
        share=False,
        debug=False,
        show_error=True,
    )


if __name__ == "__main__":
    main()
