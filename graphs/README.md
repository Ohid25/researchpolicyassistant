# LangGraph Workflow Visualizations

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
