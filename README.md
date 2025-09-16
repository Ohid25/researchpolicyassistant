# Policy Advisor Research Assistant

A ChatGPT-like AI-powered policy research assistant with examples, suggestions, and conversational interface for generating comprehensive policy reports from government and external sources.

**✨ Modern Python project** - Uses `pyproject.toml` for professional dependency management with uv!

## 🚀 Quick Start

### 1. Install uv (if you don't have it)

```bash
# Install uv package manager
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Install Dependencies

```bash
# Install all dependencies from pyproject.toml
uv sync
```

### 3. Set Up Environment Variables

Create a `.env` file with your API keys:

```bash
# Required API Keys
GEMINI_API_KEY=your_gemini_api_key_here
SERP_API_KEY=your_serpapi_key_here

# Optional: LangSmith for observability and error tracking
LANGCHAIN_API_KEY=your_langsmith_api_key_here
LANGCHAIN_PROJECT=Policy Advisor Research Assistant
LANGCHAIN_TRACING_V2=true
```

### 🔍 LangSmith Tracing

The application uses **LangGraph's built-in LangSmith integration** for comprehensive tracing:

- **Automatic Workflow Tracing**: Every agent execution is automatically traced
- **Node-Level Visibility**: See individual agent performance and outputs
- **Routing Decisions**: Track conditional routing logic between agents
- **Error Tracking**: Detailed error traces with full context
- **Performance Metrics**: Timing and resource usage for each workflow step

**Test Tracing:**
```bash
# Test the tracing setup
python test_langgraph_tracing.py
```

### 4. Run the Application

```bash
# Using uv
uv run python app.py

# Or activate the environment and run directly
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
python app.py
```

The application will start on `http://localhost:7863`

## 🎨 LangGraph Workflow Visualization

Visualize the multi-agent workflow in multiple formats:

### Quick Visualization
```bash
# Show complete workflow visualization (ASCII + Mermaid + PNG)
python app.py --graph

# Alternative complete visualization
python visualize_graph.py
```

### Specific Format Options
```bash
# ASCII diagram (terminal-friendly)
python visualize_graph.py --ascii

# Mermaid diagram (code format for documentation)
python visualize_graph.py --mermaid

# PNG image (visual diagram file) - saved to graphs/ folder
python visualize_graph.py --png

# Statistics only
python visualize_graph.py --stats

# Show available formats
python visualize_graph.py --formats
```

### Save All Formats to Files
```bash
# Save all diagrams to graphs/ folder
python visualize_graph.py --save

# Save specific format with custom filename
python visualize_graph.py --png --output my_workflow.png
python visualize_graph.py --mermaid --save --output my_diagram.mmd
python visualize_graph.py --ascii --save --output my_ascii.txt
```

### Clean Up and Management
```bash
# Clean up old graph files before generating new ones
python visualize_graph.py --clean --save

# Just clean up without generating new files
python visualize_graph.py --clean
```

**📁 Folder Structure:**
```
graphs/
├── README.md              # Documentation for graph files
├── workflow_graph.png     # Visual PNG diagram
├── workflow_diagram.mmd   # Mermaid diagram code
├── workflow_ascii.txt     # ASCII art diagram
└── .gitkeep              # Ensures folder exists in git
```

**📝 All graph files are automatically organized in the `graphs/` folder with comprehensive documentation.**

### Workflow Overview

The system uses a **4-node LangGraph workflow**:

1. **🛡️ SAFETY_CHECK** - Security validation and threat detection
2. **🔍 RESEARCH** - Policy research from .gov.uk and external sources  
3. **📊 EVALUATOR** - AI-powered report quality assessment
4. **💬 CONVERSATION** - Help, updates, and conversational assistance

**Conditional Routing:**
- Security threats → Block request
- Research requests → Research → End (user can then request evaluation)
- Evaluation requests → Evaluation → End (user-directed)
- Conversation requests → Direct assistance → End

### 🚀 Why uv with pyproject.toml?

- **Standard Python packaging**: Uses modern Python project standards
- **Fast installs**: Much faster than pip
- **Dependency management**: Clear separation of runtime and dev dependencies
- **Reproducible**: Lock file ensures exact same versions
- **Professional**: Industry-standard project structure

### 📋 Requirements

- **Python 3.12+**: Latest Python version with improved performance, better error messages, and modern features
- **uv package manager**: For fast dependency management

### 🐍 Why Python 3.12?

- **Performance**: Up to 11% faster than Python 3.11
- **Better error messages**: More helpful debugging information
- **Modern syntax**: Latest Python language features
- **Security**: Latest security updates and improvements
- **Type hints**: Enhanced type system support

## ✨ Features

### 🎨 **ChatGPT-like Interface**

- **Conversational chat interface** similar to ChatGPT
- **Example topics** in the sidebar for quick start
- **Suggestion prompts** to guide your requests
- **Real-time responses** with streaming-like experience
- **Clean, modern design** with responsive layout

### 🔍 **Research Capabilities**

- **Government Source Research**: Automatically searches .gov.uk websites
- **External Analysis**: Includes third-party analysis and commentary
- **AI-Powered Reports**: Uses Google Gemini for intelligent synthesis
- **Quality Evaluation**: AI-powered report assessment with detailed feedback
- **Report Updates**: Conversational report modifications

### 🛡️ **Security & Safety**

- **Comprehensive Safety Guardrails**: Protection against prompt injection and malicious inputs
- **Input Validation**: Multi-pattern security threat detection
- **Security Logging**: Detailed logging of blocked requests and threats
- **User-friendly Error Messages**: Clear feedback for security violations
- **Threat Classification**: Categorized security threat detection

### 📊 **Observability & Error Handling**

- **LangGraph + LangSmith Integration**: Automatic tracing of multi-agent workflow execution
- **Enhanced Error Handling**: Detailed error logging and user-friendly messages
- **Performance Tracking**: Complete monitoring of agent interactions and workflow performance
- **Distributed Tracing**: Full visibility into each agent node execution and routing decisions
- **Security Metrics**: Statistics on blocked requests and threat types
- **Error Recovery**: Graceful handling of failures with helpful suggestions

### 💬 **Interactive Features**

- **Natural conversation** about policy topics
- **Follow-up questions** and clarifications
- **Help system** with guides and examples
- **Quick actions** for common tasks
- **Conversation history** maintained during session

## 🛠️ How to Use

### **Chat Interface:**

1. **Click example topics** from the sidebar, or
2. **Type your research request** naturally, like:
   - "Generate a report on UK digital economy strategy"
   - "Research climate change policy and net zero targets"
   - "Analyze NHS digital transformation initiatives"

### **Follow-up Actions:**

- "Evaluate this report's quality"
- "Add more details about implementation"
- "Expand the funding section"
- "What are the key challenges?"

### **Quick Actions:**

- **📚 Help & Guide**: Get detailed instructions
- **🔍 Evaluate Last Report**: Assess report quality
- **🗑️ Clear Conversation**: Start fresh

## 💡 Example Conversations

**User:** "Generate a report on UK digital economy strategy"  
**Assistant:** _Searches government sources, generates comprehensive report_

**User:** "Evaluate this report's quality"  
**Assistant:** _Provides detailed AI evaluation with scores and feedback_

**User:** "Add more details about implementation timelines"  
**Assistant:** _Updates the report with expanded implementation section_

## 📁 Project Structure

```
├── app.py              # Complete ChatGPT-like application
├── pyproject.toml      # Project configuration and dependencies
├── .env               # API keys (create this)
├── reports/           # Generated reports (auto-created)
└── README.md          # This file
```

**Modern Python project** using `pyproject.toml` for dependency management and project configuration.

## 🔑 API Keys Required

- **GEMINI_API_KEY**: Get from [Google AI Studio](https://makersuite.google.com/app/apikey)
- **SERP_API_KEY**: Get from [SerpApi](https://serpapi.com/dashboard)

## 🎯 Built-in Example Topics

The sidebar includes ready-to-use examples:

- UK digital economy strategy and implementation
- Climate change policy and net zero targets
- NHS digital transformation initiatives
- Education technology in UK schools
- Housing policy and affordability crisis
- Brexit impact on trade and economy
- AI regulation and governance framework
- Green energy transition policies
- Social care reform and funding
- Transport infrastructure investment

## 🚀 Suggestion Prompts

Quick-start prompts to guide your research:

- "Generate a comprehensive policy report on..."
- "Analyze the current status of..."
- "Compare different approaches to..."
- "Evaluate the effectiveness of..."
- "Provide recommendations for improving..."

## 📊 Report Features

- **Structured Markdown format** with clear headings
- **Proper citations** with numbered references
- **British English spelling** throughout
- **Policy-focused analysis** with practical implications
- **Balanced perspectives** from government and external sources
- **Professional tone** suitable for policy advisors
- **Automatic saving** to timestamped files

## 🎨 Interface Features

- **Responsive design** works on desktop and mobile
- **Clean, modern styling** inspired by ChatGPT
- **Sidebar with examples** for quick access
- **Status indicators** for ongoing operations
- **Conversation persistence** during session
- **Easy navigation** with intuitive controls

## 🚨 Troubleshooting

- **uv not found**: Install uv with `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **Dependencies not installed**: Run `uv sync` to install from `pyproject.toml`
- **No search results**: Check your SERP_API_KEY in `.env` file
- **AI generation fails**: Verify your GEMINI_API_KEY in `.env` file
- **Slow responses**: Large topics may take 30-60 seconds
- **Network errors**: Ensure stable internet connection
- **Interface issues**: Try refreshing the page
- **Module not found**: Ensure you're in the project directory and ran `uv sync`
- **gRPC/ALTS warnings**: These Google Cloud auth warnings are harmless and can be ignored

### 📝 Common Warnings (Safe to Ignore)

**Google Cloud Authentication Warning:**
```
ALTS creds ignored. Not running on GCP and untrusted ALTS is not enabled
```
This is normal when using Google AI services locally (not on Google Cloud Platform). The application works correctly despite this warning.

## 🔧 Customization

Modern Python project structure makes it easy to:

- **Modify dependencies**: Edit `pyproject.toml`
- **Customize the chat interface**: All UI code in `app.py`
- **Add new example topics**: Update the `EXAMPLE_TOPICS` list
- **Customize AI prompts**: Modify prompt templates directly
- **Change styling**: Update the CSS in `_get_chatgpt_css()`
- **Add new features**: Everything is in the single `app.py` file

### Adding Dependencies

To add new Python packages, update the `pyproject.toml` file:

```toml
[project]
dependencies = [
    "gradio>=4.0.0",
    "your-new-package>=1.0.0",  # Add here
]
```

Then run `uv sync` to install the new dependencies.

## 📝 License

MIT License - feel free to modify and distribute.

## 🎬 Quick Demo

```bash
# 1. Clone or download the project
# 2. Install dependencies
uv sync
# 3. Create .env with your API keys
# 4. Run the application
uv run python app.py
# 5. Open http://localhost:7863
# 6. Start chatting about UK policy!
```

---

**Experience policy research like never before with a ChatGPT-style interface designed for policy professionals.**
