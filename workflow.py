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


def route_after_safety(state: AgentState) -> Literal["research", "evaluator", "conversation", END]:
    """Route after safety check based on security validation."""
    if not state.get("security_check_passed", False):
        print("🚫 Routing - Security check failed, ending workflow")
        return END

    # Check if this is a research request or conversation
    user_input = state.get("user_input", "").lower()
    print(f"🔀 Routing - user_input: '{user_input}'")

    # Research indicators
    research_keywords = [
        "policy",
        "strategy",
        "government",
        "uk",
        "report",
        "research",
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
        "generate",
        "create",
        "write",
        "produce",
    ]

    # Evaluation indicators (user-directed)
    evaluation_keywords = [
        "evaluate",
        "evaluation", 
        "assess",
        "quality",
        "review"
    ]
    
    # Conversation indicators
    conversation_keywords = [
        "update",
        "modify",
        "change",
        "add",
        "expand",
        "improve",
        "help",
        "how",
        "what can you do",
    ]

    if any(keyword in user_input for keyword in research_keywords):
        print("🔍 Routing - Detected research request")
        return "research"
    elif any(keyword in user_input for keyword in evaluation_keywords):
        print("📊 Routing - Detected evaluation request")
        return "evaluator"
    elif any(keyword in user_input for keyword in conversation_keywords):
        print("💬 Routing - Detected conversation request")
        return "conversation"
    else:
        print("💬 Routing - Default to conversation")
        return "conversation"  # Default to conversation for unclear requests


def route_after_research(state: AgentState) -> Literal[END]:
    """Route after research - always end, evaluation is user-directed."""
    research_status = state.get("research_status", "")
    
    if research_status == "completed":
        print("✅ Research completed - ending workflow (evaluation is user-directed)")
    else:
        print("❌ Research failed - ending workflow")
    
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
            "evaluator": "evaluator",
            "conversation": "conversation", 
            END: END
        },
    )

    # Research always ends (no automatic evaluation)
    builder.add_conditional_edges(
        "research", route_after_research, {END: END}
    )

    # End after evaluation or conversation
    builder.add_edge("evaluator", END)
    builder.add_edge("conversation", END)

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
    return """🏛️ Policy Advisor Research Assistant - LangGraph Workflow
═══════════════════════════════════════════════════════════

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
                ┌──────────────────┼──────────────────┐
                │                  │                  │
                ▼                  ▼                  ▼
        ┌───────────────┐  ┌───────────────┐  ┌─────────────┐
        │   RESEARCH    │  │  EVALUATOR    │  │CONVERSATION │
        │ 🔍 Researcher │  │ 📊 Quality    │  │💬 Assistant │
        │               │  │               │  │             │
        │ • Gov search  │  │ • AI assess   │  │ • Help      │
        │ • External    │  │ • Scoring     │  │ • Updates   │
        │ • AI report   │  │ • Feedback    │  │ • Q&A       │
        └───────┬───────┘  └───────┬───────┘  └──────┬──────┘
                │                  │                  │
                ▼                  ▼                  ▼
        ┌───────────────┐  ┌───────────────┐  ┌─────────────┐
        │      END      │  │      END      │  │     END     │
        │               │  │               │  │             │
        └───────────────┘  └───────────────┘  └─────────────┘

🔄 WORKFLOW LOGIC:
═══════════════════

1. 🛡️  SAFETY_CHECK (Always First)
   ├─ ❌ Security Threat → END (Block Request)
   ├─ ✅ Research Request → RESEARCH → END
   ├─ ✅ Evaluation Request → EVALUATOR → END
   └─ ✅ Conversation Request → CONVERSATION → END

2. 🔍 RESEARCH (Policy Research)
   └─ Always → END (User-directed evaluation)

3. 📊 EVALUATOR (Quality Assessment - User Directed)
   └─ Always → END

4. 💬 CONVERSATION (Help/Updates)
   └─ Always → END

📊 NODE DETAILS:
═══════════════

🛡️  SAFETY_CHECK:
   • Validates user input for security threats
   • Detects prompt injection, malicious content
   • Routes to appropriate workflow branch

🔍 RESEARCH:
   • Searches .gov.uk websites for policy info
   • Scrapes external sources if requested
   • Generates AI-powered policy reports

📊 EVALUATOR (User-Directed):
   • Triggered only when user requests evaluation
   • Assesses report quality using AI
   • Provides detailed scoring and feedback
   • Suggests improvements and recommendations

💬 CONVERSATION:
   • Handles help requests and general queries
   • Updates existing reports based on user input
   • Provides conversational assistance

🚀 FEATURES:
═══════════

• Multi-agent coordination with user-directed evaluation
• Conditional routing logic based on user intent
• Security-first approach with comprehensive validation
• Independent agent execution (no automatic chaining)
• State management across nodes
• British English policy focus
"""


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
    print("• Multi-path Routing: ✅ Research vs Conversation")
    print("• Error Handling: ✅ Built-in at each node")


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

        readme_content = """# LangGraph Workflow Visualizations

This folder contains various visualizations of the Policy Advisor Research Assistant's LangGraph workflow.

## File Types

### 📊 PNG Images (*.png)
- **workflow_graph.png** - Visual flowchart diagram of the multi-agent workflow
- Generated using LangGraph's built-in Mermaid PNG export
- Best for documentation, presentations, and visual reference

### 🔄 Mermaid Diagrams (*.mmd)
- **workflow_diagram.mmd** - Mermaid flowchart code
- Can be used in documentation systems that support Mermaid
- Compatible with GitHub, GitLab, and many documentation platforms

### 🎨 ASCII Diagrams (*.txt)
- **workflow_ascii.txt** - Terminal-friendly ASCII art representation
- Includes detailed workflow logic and node descriptions
- Perfect for terminal viewing and text-based documentation

## Workflow Overview

The LangGraph workflow consists of 4 main nodes:

1. **🛡️ SAFETY_CHECK** - Security validation and threat detection
2. **🔍 RESEARCH** - Policy research from .gov.uk and external sources
3. **📊 EVALUATOR** - AI-powered report quality assessment  
4. **💬 CONVERSATION** - Help, updates, and conversational assistance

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

These visualizations are automatically generated by the Policy Advisor Research Assistant's workflow system and represent the current state of the multi-agent LangGraph implementation.
"""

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
