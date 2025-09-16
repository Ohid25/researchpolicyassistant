#!/usr/bin/env python3
"""
LangGraph Workflow for Policy Advisor Research Assistant

This module defines the complete multi-agent workflow with ASCII visualization.
"""

import datetime
from typing import Literal
from pathlib import Path

from langgraph.graph import StateGraph, END, START

from app import AgentState
from agents import (
    safety_guardrail_node,
    research_node,
    evaluator_node,
    conversation_node,
)


def ensure_graphs_folder():
    """Ensure the graphs folder exists and is properly initialized."""
    graphs_dir = Path("graphs")
    graphs_dir.mkdir(exist_ok=True)

    # Create .gitkeep file to ensure folder is tracked in git but contents are ignored
    gitkeep_path = graphs_dir / ".gitkeep"
    if not gitkeep_path.exists():
        gitkeep_path.touch()

    return graphs_dir


def route_after_safety(state: AgentState) -> Literal["research", "conversation", END]:
    """Route after safety check based on security validation and context awareness."""
    if not state.get("security_check_passed", False):
        print("🚫 Routing - Security check failed, ending workflow")
        return END

    # Check if this is a research request or conversation
    user_input = state.get("user_input", "").lower()
    print(f"🔀 Routing - user_input: '{user_input}'")
    
    # Check if we have an existing report in the workflow state
    current_topic = state.get("topic", "")
    current_report = state.get("report", "")
    has_existing_report = bool(current_topic and current_report)
    
    print(f"🔄 DEBUG: workflow state check - has_existing_report: {has_existing_report}, current_topic: '{current_topic}'")
    
    if has_existing_report:
        print(f"📄 Routing - Existing report found for topic: '{current_topic}'")
    
    # Strong indicators for NEW research (explicit new report requests)
    new_research_keywords = [
        "generate",
        "create",
        "write",
        "produce",
        "new report",
        "research report",
    ]
    
    # Strong indicators for report updates
    update_keywords = [
        "update",
        "modify",
        "change",
        "add",
        "expand",
        "improve",
        "include",
        "add more",
        "expand the",
        "what are",
        "how",
        "why",
        "compare",
    ]
    
    # Strong indicators for conversation/help
    help_keywords = [
        "help",
        "what can you do",
        "guide",
        "how to use",
    ]
    
    # Check for explicit new research requests
    if any(keyword in user_input for keyword in new_research_keywords):
        print("🔍 Routing - Detected explicit NEW research request")
        return "research"
    
    # Check for help/conversation requests
    elif any(keyword in user_input for keyword in help_keywords):
        print("💬 Routing - Detected help/conversation request")
        return "conversation"
    
    # If we have an existing report, check if this is likely an update
    elif has_existing_report:
        # Check if this looks like an update to existing report
        if any(keyword in user_input for keyword in update_keywords):
            print("🔄 Routing - Detected update request for existing report")
            return "conversation"  # Route to conversation for updates
        
        # Check if the question contains the same topic as existing report
        topic_words = current_topic.lower().split()
        
        if any(word in user_input for word in topic_words if len(word) > 3):  # Skip short words
            print(f"🔄 Routing - Question about existing topic '{current_topic}' - treating as update")
            return "conversation"
    
    # Default routing for policy-related topics (new research)
    research_keywords = [
        "policy",
        "strategy",
        "government",
        "uk",
        "report",
        "analysis",
        "economy",
        "health",
        "education",
        "climate",
        "housing",
        "transport",
        "digital",
        "brexit",
        "nhs",
    ]
    
    if any(keyword in user_input for keyword in research_keywords):
        print("🔍 Routing - Detected research request (new topic)")
        return "research"
    else:
        print("💬 Routing - Default to conversation")
        return "conversation"


def route_after_research(state: AgentState) -> Literal["evaluator", END]:
    """Route after research - automatically go to evaluation if successful."""
    research_status = state.get("research_status", "")
    
    if research_status == "completed":
        print("✅ Research completed - automatically routing to evaluation")
        return "evaluator"
    else:
        print("❌ Research failed - ending workflow")
        return END


def route_after_conversation(state: AgentState) -> Literal["evaluator", END]:
    """Route after conversation - go to evaluation if report was updated."""
    conversation_status = state.get("conversation_status", "")
    
    if conversation_status == "report_updated":
        print("✅ Report updated in conversation - automatically routing to evaluation")
        return "evaluator"
    else:
        print(f"💬 Conversation completed ({conversation_status}) - ending workflow")
        return END


def build_policy_research_graph():
    """Build the complete policy research workflow graph with proper LangSmith tracing."""
    import os
    
    # Create the graph builder
    builder = StateGraph(AgentState)

    # Add all agent nodes
    builder.add_node("safety_check", safety_guardrail_node)
    builder.add_node("research", research_node)
    builder.add_node("evaluator", evaluator_node)
    builder.add_node("conversation", conversation_node)

    # Define the workflow edges
    builder.add_edge(START, "safety_check")

    # Conditional routing after safety check  
    builder.add_conditional_edges(
        "safety_check",
        route_after_safety,
        {
            "research": "research", 
            "conversation": "conversation", 
            END: END
        },
    )

    # Research routes to evaluation if successful
    builder.add_conditional_edges(
        "research", route_after_research, {"evaluator": "evaluator", END: END}
    )

    # Conversation routes to evaluation if report was updated
    builder.add_conditional_edges(
        "conversation", route_after_conversation, {"evaluator": "evaluator", END: END}
    )

    # End after evaluation
    builder.add_edge("evaluator", END)

    # Compile with proper LangSmith configuration
    compiled_graph = builder.compile()
    
    # Add LangSmith tracing configuration if available
    if os.getenv("LANGCHAIN_TRACING_V2") == "true":
        print("🔍 LangGraph compiled with LangSmith tracing enabled")
    else:
        print("📊 LangGraph compiled (LangSmith tracing disabled)")
    
    return compiled_graph


def save_ascii_diagram(filename: str = "workflow_ascii.txt"):
    """Save ASCII diagram to a file in the graphs folder."""
    try:
        # Ensure graphs directory exists
        graphs_dir = ensure_graphs_folder()

        # Ensure filename is just the name, not a path
        filename = Path(filename).name
        if not filename.endswith(".txt"):
            filename += ".txt"
        full_path = graphs_dir / filename

        ascii_content = get_ascii_diagram()

        with open(full_path, "w", encoding="utf-8") as f:
            f.write(ascii_content)

        print(f"✅ ASCII diagram saved to: {full_path}")
        return str(full_path)
    except Exception as e:
        print(f"❌ Error saving ASCII diagram: {e}")
        return None


def get_ascii_diagram():
    """Get the ASCII diagram as a string."""
    return """🏛️ Policy Advisor Research Assistant - LangGraph Workflow (Auto-Evaluation)
═══════════════════════════════════════════════════════════════════════

                           ┌─────────────┐
                           │    START    │
                           └──────┬──────┘
                                  │
                                  ▼
                        ┌─────────────────────┐
                        │   SAFETY_CHECK      │
                        │  🛡️ Security Guard   │
                        │                     │
                        │ • Input validation  │
                        │ • Threat detection  │
                        │ • Security logging  │
                        └──────────┬──────────┘
                                   │
                    ┌──────────────┼──────────────┐
                    │              │              │
                    ▼              ▼              ▼
            ┌───────────────┐  ┌───────────────┐
            │   RESEARCH    │  │CONVERSATION │
            │ 🔍 Researcher │  │💬 Assistant │
            │               │  │             │
            │ • Gov search  │  │ • Help      │
            │ • External    │  │ • Updates   │
            │ • AI report   │  │ • Q&A       │
            │ • Save file   │  │ • Guidance  │
            └───────┬───────┘  └──────┬──────┘
                    │                        │
                    ▼ ✅ SUCCESS           ▼
            ┌───────────────┐            ┌─────────────┐
            │  EVALUATOR    │            │     END     │
            │ 📊 AUTO Quality │            │             │
            │               │            └─────────────┘
            │ • Uses fresh  │
            │   report      │
            │ • AI scoring  │
            │ • Feedback    │
            └───────┬───────┘
                    │
                    ▼
            ┌───────────────┐
            │      END      │
            │ (Report+Eval)│
            └───────────────┘

🔄 SIMPLIFIED WORKFLOW LOGIC (Auto-Evaluation):
══════════════════════════════════════════════

1. 🛡️  SAFETY_CHECK (Always First)
   ├─ ❌ Security Threat → END (Block Request)
   ├─ ✅ Research Keywords → RESEARCH → AUTO-EVALUATOR → END
   └─ ✅ Conversation Keywords → CONVERSATION → END

2. 🔍 RESEARCH (Report Generation) ⭐ AUTOMATIC CHAIN ⭐
   ├─ Triggers on: "generate", "research", "policy", "strategy", "government", etc.
   ├─ Creates NEW report from scratch
   ├─ Searches .gov.uk + external sources
   ├─ Generates comprehensive AI report
   ├─ Saves to file + prints to console
   └─ SUCCESS → Automatically routes to EVALUATOR

3. 📊 EVALUATOR (Automatic Quality Assessment) ⭐ AUTO-TRIGGERED ⭐
   ├─ ⚙️ AUTOMATICALLY triggered after successful research
   ├─ Uses FRESH report from research node (not app_state)
   ├─ Provides AI quality scoring and detailed feedback
   ├─ Evaluates: Structure, Content, Sources, Writing Quality
   ├─ Returns combined Report + Evaluation to user
   └─ Always → END (complete workflow)

4. 💬 CONVERSATION (Help/Updates/Questions)
   ├─ Triggers on: "help", "update", "modify", "what can you do"
   ├─ Handles general assistance and guidance
   └─ Always → END

📊 DETAILED NODE BEHAVIOR (Auto-Evaluation Model):
════════════════════════════════════════════════

🛡️  SAFETY_CHECK:
   • Validates user input for security threats
   • Detects prompt injection, malicious content
   • Routes to RESEARCH (auto-evaluation) or CONVERSATION
   • Simplified routing: No separate evaluation paths

🔍 RESEARCH NODE (Chain Initiator):
   • Searches .gov.uk websites for policy information
   • Scrapes external sources for comprehensive analysis
   • Uses Gemini Pro AI to generate detailed reports
   • Saves reports to timestamped files in reports/ folder
   • Prints complete report to console for immediate viewing
   • ⚙️ AUTOMATICALLY chains to EVALUATOR on success
   • Updates workflow state with fresh report for evaluation

📊 EVALUATOR NODE (Auto-Chain Target) ⭐ NEW BEHAVIOR ⭐:
   ✅ NEW: Automatically triggered after research success
   ✅ NEW: Uses fresh report from research node in same workflow
   ✅ NEW: No user action required - completely automatic
   ✅ NEW: Returns combined report + evaluation output
   ❌ OLD: No longer triggered by user "evaluate" commands
   ❌ OLD: No longer uses app_state report from previous sessions
   
   Process:
   1. Receives fresh report + topic from research node
   2. Uses Gemini Flash AI for efficient quality assessment
   3. Provides detailed scoring (Structure, Content, Sources, Writing)
   4. Returns evaluation with actionable recommendations
   5. Combined with research report for single user response

💬 CONVERSATION NODE:
   • Handles help requests and general queries
   • Provides guidance on using the system
   • Can answer questions about policy topics
   • Independent workflow path (no chaining)

🎯 WORKFLOW TRIGGER EXAMPLES (Simplified):
═════════════════════════════════════════════

✅ THESE TRIGGER RESEARCH → AUTO-EVALUATION CHAIN:
   • "Generate a report on NHS policy"
   • "Research UK housing strategy"
   • "Create analysis of climate policy"
   • "Policy report on digital transformation"
   • "Analyse government education strategy"
   • "Study Brexit impact on economy"
   • "Write report on transport infrastructure"
   
   ➡️ Result: Report + Automatic Quality Evaluation

✅ THESE TRIGGER CONVERSATION NODE:
   • "Help me use this system"
   • "What can you do?"
   • "How does this work?"
   • "Update my settings"
   • "Modify the interface"
   
   ➡️ Result: Direct assistance and guidance

❌ NO LONGER SUPPORTED (Automatic Now):
   • "Evaluate this report" → Now automatic after research
   • "Assess report quality" → Included in research response
   • "Review last report" → No separate evaluation needed

🚀 KEY FEATURES (Auto-Evaluation Model):
══════════════════════════════════════

• 🔄 Simplified multi-agent coordination with automatic chaining
• 🎯 Streamlined routing: Research or Conversation (no manual evaluation)
• 🛡️ Security-first approach with comprehensive validation
• ⚙️ ⭐ AUTOMATIC Research → Evaluation chaining (no user intervention)
• 📝 State management within single workflow execution
• 🇬🇧 British English policy focus throughout
• 💾 Automatic report saving and console output
• 📊 ⭐ INTEGRATED evaluation in every research response
• 🖥️ Real-time status feedback in Gradio interface
• 🚀 Single-request complete workflow (Report + Quality Assessment)
• 📱 Simplified user experience (no separate evaluation button)"""


def print_graph_ascii():
    """Print ASCII representation of the LangGraph workflow."""
    ascii_graph = get_ascii_diagram()
    print(ascii_graph)


def print_graph_stats():
    """Print statistics about the graph structure."""

    print("\n📈 GRAPH STATISTICS:")
    print("═══════════════════")
    print("• Total Nodes: 4 (safety_check, research, evaluator, conversation)")
    print("• Entry Point: START")
    print("• Exit Points: END")
    print("• Conditional Edges: 2 (after safety_check, after research)")
    print("• Direct Edges: 3 (START→safety_check, evaluator→END, conversation→END)")
    print("• Security Layer: ✅ Always active")
    print("• Streamlined Routing: ✅ Research (auto-evaluation) vs Conversation")
    print("• Auto-Evaluation: ✅ Automatic chaining Research → Evaluator")
    print("• State Management: ✅ Fresh report passed within single workflow")
    print("• Error Handling: ✅ Built-in at each node")
    print("• User Experience: ✅ Single request = Report + Evaluation")
    
    print("\n🎯 ROUTING BEHAVIOR (Simplified):")
    print("═══════════════════════════════════")
    print("• Research Chain: generate, research, policy, strategy, government")
    print("• Conversation Only: help, update, modify, what can you do")
    print("• Auto-Evaluation: ⚙️ Triggers automatically after research success")
    print("• No Manual Evaluation: ❌ evaluate, assess, quality (now automatic)")
    print("• Chained Execution: Research → Evaluator → Combined Output")


def generate_mermaid_diagram(
    save_to_file: bool = False, filename: str = "workflow_diagram.mmd"
):
    """Generate Mermaid diagram representation of the workflow."""
    try:
        graph = build_policy_research_graph()
        mermaid_code = graph.get_graph().draw_mermaid()

        print("\n🔄 MERMAID DIAGRAM:")
        print("=" * 50)
        print(mermaid_code)
        print("=" * 50)

        if save_to_file:
            # Ensure graphs directory exists
            graphs_dir = ensure_graphs_folder()

            # Ensure filename is just the name, not a path
            filename = Path(filename).name
            if not filename.endswith(".mmd"):
                filename += ".mmd"
            full_path = graphs_dir / filename

            with open(full_path, "w", encoding="utf-8") as f:
                f.write(mermaid_code)

            print(f"✅ Mermaid diagram saved to: {full_path}")

        return mermaid_code
    except Exception as e:
        print(f"❌ Error generating Mermaid diagram: {e}")
        return None


def save_graph_png(filename: str = "workflow_graph.png"):
    """Save the workflow graph as a PNG file in the graphs folder."""
    try:
        # Ensure graphs directory exists
        graphs_dir = ensure_graphs_folder()

        # Ensure filename is just the name, not a path
        filename = Path(filename).name
        full_path = graphs_dir / filename

        graph = build_policy_research_graph()
        png_data = graph.get_graph().draw_mermaid_png()

        with open(full_path, "wb") as f:
            f.write(png_data)

        print(f"✅ Graph saved as PNG: {full_path}")
        return str(full_path)
    except ImportError:
        print("❌ PNG generation requires additional dependencies:")
        print("   pip install pygraphviz")
        print("   or")
        print("   pip install pillow")
        return None
    except Exception as e:
        print(f"❌ Error saving PNG: {e}")
        return None


def print_graph_formats():
    """Show available graph visualization formats."""
    print("\n📊 AVAILABLE VISUALIZATION FORMATS:")
    print("=" * 40)
    print("1. 🎨 ASCII Art (Terminal-friendly)")
    print("2. 🔄 Mermaid Diagram (Code format)")
    print("3. 🖼️  PNG Image (Visual diagram)")
    print("4. 📈 Statistics (Graph metrics)")
    print("\n📁 OUTPUT LOCATIONS:")
    print("=" * 20)
    print("• All files saved to: graphs/ folder")
    print("• ASCII diagrams: graphs/*.txt")
    print("• Mermaid diagrams: graphs/*.mmd")
    print("• PNG images: graphs/*.png")


def clean_graphs_folder():
    """Clean up old graph files in the graphs folder."""
    try:
        graphs_dir = ensure_graphs_folder()

        # List of files to clean up
        files_to_clean = [
            "workflow_graph.png",
            "workflow_diagram.mmd",
            "workflow_ascii.txt",
            "README.md",
        ]

        cleaned_files = []
        for filename in files_to_clean:
            file_path = graphs_dir / filename
            if file_path.exists():
                file_path.unlink()
                cleaned_files.append(filename)

        if cleaned_files:
            print(f"🧹 Cleaned up {len(cleaned_files)} old graph files")
        else:
            print("✅ No old graph files to clean up")

        return cleaned_files
    except Exception as e:
        print(f"❌ Error cleaning graphs folder: {e}")
        return []


def create_graphs_readme():
    """Create a README file in the graphs folder explaining the contents."""
    try:
        # Ensure graphs directory exists
        graphs_dir = ensure_graphs_folder()

        readme_content = '''# LangGraph Workflow Visualizations

This folder contains various visualizations of the Policy Advisor Research Assistant LangGraph workflow.

## File Types

### PNG Images (*.png)
- **workflow_graph.png** - Visual flowchart diagram of the multi-agent workflow
- Generated using LangGraph built-in Mermaid PNG export
- Best for documentation, presentations, and visual reference

### Mermaid Diagrams (*.mmd)
- **workflow_diagram.mmd** - Mermaid flowchart code
- Can be used in documentation systems that support Mermaid
- Compatible with GitHub, GitLab, and many documentation platforms

### ASCII Diagrams (*.txt)
- **workflow_ascii.txt** - Terminal-friendly ASCII art representation
- Includes detailed workflow logic and node descriptions
- Perfect for terminal viewing and text-based documentation

## Workflow Overview

The LangGraph workflow consists of 4 main nodes:

1. **SAFETY_CHECK** - Security validation and threat detection
2. **RESEARCH** - Policy research from .gov.uk and external sources
3. **EVALUATOR** - AI-powered report quality assessment (uses existing reports)
4. **CONVERSATION** - Help, updates, and conversational assistance

## Key Behavior: Evaluator Node

The EVALUATOR node is designed to:
- Use existing reports from previous research sessions
- NOT generate new research or reports
- Provide quality assessment and scoring
- Trigger only on evaluation-specific keywords

## Regenerating Files

To regenerate these visualizations:

```bash
# Generate all formats
python visualize_graph.py --save

# Generate specific formats
python visualize_graph.py --png
python visualize_graph.py --mermaid --save
python visualize_graph.py --ascii --save
```

## Integration

These visualizations represent the current state of the multi-agent LangGraph implementation.
'''
        readme_path = graphs_dir / "README.md"
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(readme_content)

        print(f"✅ Graphs README created: {readme_path}")
        return str(readme_path)
    except Exception as e:
        print(f"❌ Error creating graphs README: {e}")
        return None


def invoke_workflow_with_tracing(initial_state: AgentState, config: dict = None):
    """Invoke the workflow with proper LangSmith tracing."""
    import os
    from uuid import uuid4
    
    # Build the graph
    graph = build_policy_research_graph()
    
    # Set up tracing configuration
    if config is None:
        config = {}
    
    # Add run ID for tracing if LangSmith is enabled
    if os.getenv("LANGCHAIN_TRACING_V2") == "true":
        if "run_id" not in config:
            config["run_id"] = str(uuid4())
        
        # Add metadata for better tracing
        config.update({
            "metadata": {
                "workflow_type": "policy_research",
                "user_input": initial_state.get("user_input", "")[:100],  # First 100 chars
                "include_external": initial_state.get("include_external_sources", True),
                "timestamp": str(datetime.datetime.now())
            },
            "tags": ["policy_research", "multi_agent", "langgraph"]
        })
        
        print(f"🔍 Starting LangGraph workflow with tracing (run_id: {config['run_id'][:8]}...)")
    
    try:
        # Invoke the graph with the configuration
        result = graph.invoke(initial_state, config=config)
        
        if os.getenv("LANGCHAIN_TRACING_V2") == "true":
            print("✅ Workflow completed with full LangSmith tracing")
        
        return result
    except Exception as e:
        print(f"❌ Workflow execution failed: {e}")
        raise


def visualize_workflow(format_type: str = "all", save_files: bool = False):
    """Complete workflow visualization with multiple format options."""

    print("\n" + "=" * 80)
    print("🎨 LANGGRAPH WORKFLOW VISUALIZATION")
    print("=" * 80)

    if format_type in ["all", "ascii"]:
        # Print ASCII graph
        print_graph_ascii()
        if save_files:
            save_ascii_diagram()

    if format_type in ["all", "stats"]:
        # Print statistics
        print_graph_stats()

    if format_type in ["all", "mermaid"]:
        # Generate Mermaid diagram
        generate_mermaid_diagram(save_to_file=save_files)

    if format_type in ["all", "png"]:
        # Save PNG file
        save_graph_png()

    if format_type == "formats":
        # Show available formats
        print_graph_formats()

    if save_files and format_type == "all":
        # Create README for the graphs folder
        create_graphs_readme()
        print(f"\n📁 All files saved to: graphs/")
        print(f"📖 Documentation: graphs/README.md")

    print("\n" + "=" * 80)
    print("✅ Visualization Complete!")
    print("=" * 80)


if __name__ == "__main__":
    # Run visualization when script is executed directly
    visualize_workflow()
