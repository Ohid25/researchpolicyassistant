#!/usr/bin/env python3
"""
LangGraph Agent Nodes for Policy Advisor Research Assistant

This module contains the individual agent nodes that make up the multi-agent system.
"""

import os
import datetime
import requests
from bs4 import BeautifulSoup
import serpapi
from typing import Dict, List, Optional

from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app import AgentState, SecurityThreat, SafetyGuardrail, get_model
from report_manager import ReportManager
from pathlib import Path

# Initialize global ReportManager instance
_report_manager = None

def get_report_manager() -> ReportManager:
    """Get or create the global ReportManager instance."""
    global _report_manager
    if _report_manager is None:
        reports_dir = Path("reports")
        _report_manager = ReportManager(reports_dir)
    return _report_manager


def safety_guardrail_node(state: AgentState) -> AgentState:
    """Safety guardrail agent that validates user input for security threats."""
    print("---SAFETY GUARDRAIL NODE RUNNING---")

    try:
        user_input = state.get("user_input", "")
        print(f"🛡️ Safety node - user_input: '{user_input}'")

        if not user_input:
            return {
                "security_check_passed": False,
                "error_message": "No user input provided",
                "messages": [
                    AIMessage(content="❌ No input provided for security validation")
                ],
            }

        # Create safety guardrail instance
        safety_guardrail = SafetyGuardrail()

        # Validate input
        is_safe, threat = safety_guardrail.validate_input(user_input)

        if not is_safe:
            # Log security event
            safety_guardrail.log_security_event(threat, user_input)

            return {
                "security_check_passed": False,
                "threat_detected": threat,
                "error_message": f"Security threat detected: {threat.threat_type}",
                "user_input": user_input,  # Preserve user_input even on security failure
                "messages": [
                    AIMessage(content=safety_guardrail.get_security_response(threat))
                ],
            }

        return {
            "security_check_passed": True,
            "threat_detected": None,
            "user_input": user_input,  # Preserve user_input for downstream nodes
            "messages": [AIMessage(content="✅ Security validation passed")],
        }

    except Exception as e:
        error_msg = f"Safety guardrail failed: {str(e)}"
        print(f"Error in safety_guardrail_node: {error_msg}")
        return {
            "security_check_passed": False,
            "error_message": error_msg,
            "user_input": state.get("user_input", ""),  # Preserve user_input on error
            "messages": [
                AIMessage(content=f"❌ Security validation error: {error_msg}")
            ],
        }


def research_node(state: AgentState) -> AgentState:
    """Research agent that performs policy research on .gov.uk sites."""
    print("---RESEARCH NODE RUNNING---")

    try:
        # Get topic from state, or use user_input as topic if topic is empty
        topic = state.get("topic", "") or state.get("user_input", "")
        include_external = state.get("include_external_sources", True)
        
        print(f"🔍 Research node - topic: '{topic}', user_input: '{state.get('user_input', '')}'")

        if not topic:
            print("❌ Research node - No topic found in state")
            return {
                "research_status": "failed",
                "error_message": "No topic provided for research",
                "topic": topic,  # Preserve topic (even if empty)
                "user_input": state.get("user_input", ""),  # Preserve user_input
                "messages": [AIMessage(content="❌ No research topic provided")],
            }

        model = get_model("pro")

        # Create search client instance
        serpapi_key = os.getenv("SERP_API_KEY")
        if not serpapi_key:
            return {
                "research_status": "failed",
                "error_message": "SERP_API_KEY not found",
                "topic": topic,  # Preserve topic
                "user_input": state.get("user_input", ""),  # Preserve user_input
                "report": "Could not perform research: SerpApi API key not configured.",
                "sources": [],
                "messages": [AIMessage(content="❌ Search API key not configured")],
            }

        # Perform government search
        print(f"🔍 Searching .gov.uk for: {topic}")

        try:
            client = serpapi.Client(api_key=serpapi_key)
            results = client.search(
                {
                    "engine": "google",
                    "q": f"site:gov.uk {topic}",
                    "num": 10,
                    "gl": "gb",
                    "hl": "en",
                    "location": "United Kingdom",
                }
            )

            organic_results = results.get("organic_results", [])
            if not organic_results:
                return {
                    "research_status": "failed",
                    "error_message": "No search results found on .gov.uk websites",
                    "report": "Could not find sufficient information on .gov.uk websites for this topic.",
                    "sources": [],
                    "messages": [
                        AIMessage(content="❌ No relevant .gov.uk sources found")
                    ],
                }

            # Scrape content from search results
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

            # Add external sources if requested
            external_sources = []
            if include_external:
                print("🌐 Searching for external references...")
                try:
                    exclude_domains = "-site:gov.uk -site:parliament.uk -site:nhs.uk"
                    search_query = f"{topic} {exclude_domains} (analysis OR commentary OR report OR study OR review)"

                    ext_results = client.search(
                        {
                            "engine": "google",
                            "q": search_query,
                            "num": 5,
                            "gl": "gb",
                            "hl": "en",
                            "location": "United Kingdom",
                        }
                    )

                    ext_organic_results = ext_results.get("organic_results", [])

                    for i, result in enumerate(ext_organic_results):
                        link = result["link"]
                        print(f"🔗 Scraping external source: {link}")

                        try:
                            response = requests.get(link, headers=headers, timeout=10)
                            response.raise_for_status()
                            soup = BeautifulSoup(response.text, "html.parser")

                            title = soup.title.string if soup.title else "No Title"
                            text_content = " ".join(
                                p.get_text() for p in soup.find_all("p")
                            )

                            if text_content:
                                search_results_text += f"--- External Source {i + 1}: {title} ({link}) ---\n{text_content[:1500]}\n\n"
                                external_sources.append(
                                    {"title": title, "url": link, "type": "external"}
                                )

                        except requests.RequestException as e:
                            print(f"❌ Could not scrape external source {link}: {e}")

                except Exception as e:
                    print(f"⚠️ External search failed: {e}")

            # Combine all sources
            all_sources = sources + external_sources

            if not search_results_text:
                return {
                    "research_status": "failed",
                    "error_message": "Could not extract content from search results",
                    "report": "No content could be extracted from the search results.",
                    "sources": [],
                    "messages": [
                        AIMessage(content="❌ Could not extract content from sources")
                    ],
                }

            # Generate report using AI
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

            # Generate report
            chain = prompt | model | StrOutputParser()
            report = chain.invoke(
                {"topic": topic, "search_results": search_results_text}
            )
            
            # Save report using ReportManager
            report_id = None
            report_filepath = None
            try:
                report_manager = get_report_manager()
                report_id, report_filepath = report_manager.save_new_report(
                    content=report,
                    topic=topic,
                    sources=all_sources,
                    metadata={
                        "gov_sources_count": len(sources),
                        "external_sources_count": len(external_sources),
                        "include_external": include_external,
                        "generation_timestamp": datetime.datetime.now().isoformat(),
                        "generated_via": "workflow"
                    }
                )
                print(f"✅ Research completed - automatically routing to evaluation")
            except Exception as save_error:
                print(f"⚠️ Report saving failed: {save_error}")
                # Continue without saving - don't fail the whole workflow
            
            return {
                "research_status": "completed",
                "topic": topic,  # Set the topic in the state for other nodes
                "report": report,
                "report_id": report_id,  # Add report ID to state
                "report_filepath": report_filepath,  # Add file path to state
                "sources": all_sources,
                "messages": [
                    AIMessage(
                        content=f"✅ Research completed! Found {len(sources)} government sources and {len(external_sources)} external sources"
                    )
                ],
                "report_history": [report],
            }

        except Exception as search_error:
            error_msg = f"Search failed: {str(search_error)}"
            print(f"Error in search: {error_msg}")
            return {
                "research_status": "failed",
                "error_message": error_msg,
                "messages": [AIMessage(content=f"❌ Search error: {error_msg}")],
            }

    except Exception as e:
        error_msg = f"Research failed: {str(e)}"
        print(f"Error in research_node: {error_msg}")
        return {
            "research_status": "failed",
            "error_message": error_msg,
            "messages": [AIMessage(content=f"❌ Research error: {error_msg}")],
        }


def evaluator_node(state: AgentState) -> AgentState:
    """Evaluator agent that assesses report quality and provides feedback."""
    print("---EVALUATOR NODE RUNNING---")

    try:
        report = state.get("report", "")
        topic = state.get("topic", "")

        if not report:
            return {
                "evaluation_status": "failed",
                "error_message": "No report provided for evaluation",
                "evaluation": "Cannot evaluate: No report content available",
                "messages": [
                    AIMessage(content="❌ No report available for evaluation")
                ],
            }

        # Check if we have API key for evaluation
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            # Return demo evaluation
            demo_evaluation = f"""# 📋 Report Evaluation (Demo Mode)

### Overall Score: **8.5/10** ⭐⭐⭐⭐⭐

### Detailed Assessment:

#### Structure and Organisation: **9/10** ✅
- Clear structure and logical flow
- Appropriate use of headings and sections  
- Covers main policy areas comprehensively

#### Content Quality: **8/10** ✅
- Good depth of analysis for the topic
- Relevant policy context and implications
- Balanced presentation of information

#### Source Usage: **8/10** ✅
- Appropriate mix of government and external sources
- Proper citation format throughout
- Credible and relevant references

#### Writing Quality: **9/10** ✅
- Clear, professional language
- Proper British English usage
- Good readability and flow

### Recommendation: **Approve with minor revisions**

*Note: This is a demonstration evaluation. Configure GEMINI_API_KEY for AI-powered evaluation.*

---
**Evaluation completed:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}"""

            return {
                "evaluation_status": "completed",
                "evaluation": demo_evaluation,
                "messages": [AIMessage(content="✅ Demo evaluation completed")],
            }

        model = get_model("flash")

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

        # Add timestamp
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        evaluation_with_timestamp = f"""# 🔍 AI Quality Evaluation

{evaluation}

---
**Evaluation completed:** {timestamp}"""

        return {
            "evaluation_status": "completed",
            "evaluation": evaluation_with_timestamp,
            "messages": [AIMessage(content="✅ AI evaluation completed")],
        }

    except Exception as e:
        error_msg = f"Evaluation failed: {str(e)}"
        print(f"Error in evaluator_node: {error_msg}")
        return {
            "evaluation_status": "failed",
            "error_message": error_msg,
            "evaluation": f"Evaluation failed: {error_msg}",
            "messages": [AIMessage(content=f"❌ Evaluation error: {error_msg}")],
        }


def conversation_node(state: AgentState) -> AgentState:
    """Conversation agent that handles follow-up questions, report updates, and general chat."""
    print("---CONVERSATION NODE RUNNING---")

    try:
        user_input = state.get("user_input", "")
        print(f"💬 Conversation node - user_input: '{user_input}'")
        
        if not user_input:
            return {
                "error_message": "No user input for conversation",
                "messages": [AIMessage(content="❌ No conversation input provided")],
            }

        # Check if we have API key
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return {
                "error_message": "GEMINI_API_KEY required for conversation",
                "messages": [
                    AIMessage(
                        content="❌ GEMINI_API_KEY required for conversation features"
                    )
                ],
            }

        model = get_model("flash")
        user_input_lower = user_input.lower()
        
        # Get current report information from workflow state
        current_report = state.get("report", "")
        current_topic = state.get("topic", "")
        report_id = state.get("report_id", "")
        has_existing_report = bool(current_topic and current_report)
        
        # Also get app_state for updating it after changes
        from app import app_state
        
        print(f"📄 Conversation context - Has report: {has_existing_report}, Topic: '{current_topic}'")
        
        # Handle help requests first
        if any(word in user_input_lower for word in ["help", "what can you do", "commands"]):
            help_message = """# 🏛️ Policy Research Assistant - Help Guide

## What I Can Do:

### 📊 **Generate Policy Reports**
- Research UK government policies using official .gov.uk sources
- Include external analysis and commentary
- Create comprehensive, well-structured reports

### 🔍 **Evaluate & Improve**
- Assess report quality using AI evaluation
- Provide detailed feedback and scoring
- Update reports based on your requests

### 💬 **Conversational Interface**
- Chat naturally about policy topics
- Ask follow-up questions
- Request specific modifications

## Example Requests:
- "Generate a report on UK digital economy strategy"
- "Evaluate this report's quality"
- "Add more details about implementation timelines"

What would you like to research today?"""

            return {
                "conversation_status": "help_provided",
                "messages": [AIMessage(content=help_message)]
            }
        
        # Handle report updates if we have an existing report
        elif has_existing_report:
            print(f"🔄 Processing update/question about existing report: {current_topic}")
            
            # Enhanced prompt for better change tracking and update handling
            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        """You are an expert policy report editor and analyst. Your task is to intelligently respond to questions or update requests about existing reports.

Your approach depends on the type of request:

**FOR UPDATE REQUESTS** (words like: update, modify, add, expand, improve, include):
1. Carefully read the existing report and the update request
2. Make targeted improvements while preserving the overall structure
3. Maintain the same professional tone and British English spelling
4. Keep citations and references intact, adding new ones if needed
5. Ensure updated content flows naturally with existing content
6. Focus on the specific areas mentioned in the update request
7. Return ONLY the updated report content without metadata headers
8. Do NOT add [UPDATED] markers - this will be handled automatically

**FOR ANALYTICAL QUESTIONS** (words like: what, how, why, compare, effective):
1. Analyze the existing report content
2. Provide specific, detailed answers based on the report
3. Quote relevant sections where appropriate
4. If the report doesn't contain sufficient information for a complete answer, suggest what could be added
5. Maintain a professional, informative tone

**IMPORTANT FORMATTING:**
- Use British English spelling throughout
- Maintain markdown formatting
- For updates: return the complete updated report
- For questions: provide a comprehensive analytical response
- Always be specific and cite information from the report when possible

At the end of update responses, on a new line, list the main sections that were significantly modified, starting with "CHANGED_SECTIONS: " followed by a comma-separated list.

Example for updates:
CHANGED_SECTIONS: Executive Summary, Policy Implications, Implementation""",
                    ),
                    (
                        "user",
                        f"Report Topic: {current_topic}\n\nUser Request: {user_input}\n\nCurrent Report Content:\n\n{current_report}",
                    ),
                ]
            )

            chain = prompt | model | StrOutputParser()
            ai_response = chain.invoke({})
            
            # Check if this is an update request vs analytical question
            is_update_request = any(
                word in user_input_lower 
                for word in ["update", "modify", "change", "add", "expand", "improve", "include", "add more"]
            )
            
            if is_update_request and report_id:
                print("🔄 Processing as report update with ReportManager")
                
                # Extract changed sections and clean content
                changed_sections = []
                updated_content = ai_response
                
                if "CHANGED_SECTIONS:" in ai_response:
                    parts = ai_response.split("CHANGED_SECTIONS:", 1)
                    updated_content = parts[0].strip()
                    changed_sections_text = parts[1].strip()
                    changed_sections = [s.strip() for s in changed_sections_text.split(",") if s.strip()]
                
                try:
                    # Update using ReportManager
                    report_manager = get_report_manager()
                    filepath, new_version = report_manager.update_report(
                        report_id=report_id,
                        updated_content=updated_content,
                        update_description=user_input,
                        changed_sections=changed_sections
                    )
                    
                    # Update app_state
                    app_state["current_report"] = updated_content
                    app_state["report_filepath"] = filepath
                    
                    return {
                        "report": updated_content,
                        "report_id": report_id,
                        "report_filepath": filepath,
                        "topic": current_topic,
                        "report_history": [updated_content],
                        "conversation_status": "report_updated",  # Signal for routing to evaluation
                        "messages": [
                            AIMessage(
                                content=f"✅ Report updated to version {new_version}! Updated sections marked with 🔄 *[UPDATED]* in the saved file."
                            )
                        ],
                    }
                    
                except Exception as update_error:
                    print(f"❌ Report update failed: {update_error}")
                    return {
                        "conversation_status": "update_failed",
                        "error_message": f"Report update failed: {str(update_error)}",
                        "messages": [
                            AIMessage(
                                content=f"❌ Failed to save report update: {str(update_error)}. The content was updated but not saved."
                            )
                        ],
                    }
            
            else:
                print("💬 Processing as analytical question about existing report")
                # This is an analytical question about the existing report
                return {
                    "conversation_status": "analytical_response",
                    "messages": [AIMessage(content=ai_response)]
                }
        
        else:
            # No existing report - general conversation
            print("💬 General conversation - no existing report")
            response = f"""👋 **Hello! I'm your Policy Research Assistant**

I can help you with UK government policy research and analysis. Here's what I can do:

**🔍 Research & Reports:**
- Generate comprehensive policy reports from government sources
- Include external analysis and commentary
- Focus on specific policy areas or topics

**📊 Analysis & Evaluation:**
- Evaluate report quality and provide feedback
- Update and modify existing reports
- Answer questions about policy findings

**Your message:** "{user_input}"

To get started:
- Ask me to generate a report on a specific policy topic
- Try one of the example topics from the sidebar
- Be specific about the policy area you're interested in

What would you like to research today?"""

            return {
                "conversation_status": "general_chat",
                "messages": [AIMessage(content=response)]
            }

    except Exception as e:
        error_msg = f"Conversation failed: {str(e)}"
        print(f"Error in conversation_node: {error_msg}")
        return {
            "conversation_status": "failed",
            "error_message": error_msg,
            "messages": [AIMessage(content=f"❌ Conversation error: {error_msg}")],
        }
