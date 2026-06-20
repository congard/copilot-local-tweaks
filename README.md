# copilot-local-tweaks

A FastAPI-based reverse proxy that intercepts and modifies Copilot API requests before forwarding them to a local LLM backend. Designed to reduce cache misses by stripping verbose, session-unique context from prompts.

## What It Does

> [!NOTE]
> TL;DR: This script reduces cache misses when switching between chats in Copilot,
> because at least the per-agent-type system prompt (Agent/Plan/Ask) remains stable.
> I switch chats frequently (you should too!) on a per-task basis, so my goal was to 
> stabilize Copilot's system prompt.

> [!NOTE]
> Tested with **Qwen3.6 27B** (`Qwen3.6-27B-UD-Q4_K_XL-MTP.gguf`) + **llama.cpp** + **7900XTX** (ROCm) + **VS Code Insiders 1.124** + **Copilot**.

This proxy sits between VS Code Copilot and a local OpenAI-compatible API server, and performs two main transformations on incoming `/v1/chat/completions` requests:

1. **Session log removal** - Strips lines containing `VSCODE_TARGET_SESSION_LOG` from the system message, since these values change every chat session and cause cache misses:
   ```diff
    The following template variables are available for this session:
    - VSCODE_USER_PROMPTS_FOLDER: /home/congard/.config/Code - Insiders/User/prompts
   - - VSCODE_TARGET_SESSION_LOG: /home/congard/.config/Code - Insiders/User/workspaceStorage/24626e07663365528ea6a872c30d1676/GitHub.copilot-chat/debug-logs/208c7a30-45ff-498e-a3fd-65dcb1cbd6f4
    When a skill or instruction references {{VSCODE_VARIABLE_NAME}}, substitute the corresponding value above.
   ```
2. **Context tag compression** - Replaces verbose context-based `<workspace_info>`, `<userMemory>`, `<sessionMemory>`, and `<repoMemory>` tag contents with short stable placeholder text, keeping the prompt prefix consistent across requests so the LLM's context cache stays warm:
   ```diff
   <workspace_info>
    I am working in a workspace with the following folders:
    - /home/congard/Development/copilot-local-tweaks
   - I am working in a workspace that has the following structure:
   - ```
   - main.py
   - pyproject.toml
   - README.md
   - copilot_local_tweaks.egg-info/
   - 	dependency_links.txt
   - 	PKG-INFO
   - 	requires.txt
   - 	SOURCES.txt
   - 	top_level.txt
   - ```
   - This is the state of the context at this point in the conversation...
   + You can use tools to collect more context if needed.
   </workspace_info>
   <userMemory>
   - The following are your persistent user memory notes...
   - ## notes.md
   - # Random Notes
   - - This is a randomly created memory file
   + Use the memory tool to read or store persistent notes under /memories/.
   </userMemory>
   <sessionMemory>
   - Session memory (/memories/session/) is empty. No session notes have been created yet.
   + Session memory can be retrieved using tools.
   </sessionMemory>
   <repoMemory>
   - Repository memory (/memories/repo/) is empty. No workspace-scoped notes have been created yet.
   + Repository memory can be retrieved using tools.
   </repoMemory>
   ```

All other routes are proxied through unchanged with full streaming support.

## Prerequisites

- Python >= 3.11
- A local OpenAI-compatible API server (e.g., llama.cpp, LM Studio, vLLM)
- Visual Studio Code Insiders 1.124+ (Insiders support custom OpenAI-compatible endpoints)

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd copilot-local-tweaks

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -e .
```

## Usage

```bash
python -m copilot_local_tweaks.main --help
# or
copilot-local-tweaks --help

# Start the proxy (defaults)
copilot-local-tweaks
# Listens on 0.0.0.0:12346, forwards to http://127.0.0.1:12345

# Custom target and port
copilot-local-tweaks --target http://127.0.0.1:11434 --port 11435
```

### CLI Arguments

| Argument    | Default                  | Description                              |
|-------------|--------------------------|------------------------------------------|
| `--target`  | `http://127.0.0.1:12345` | URL of the upstream LLM API server       |
| `--host`    | `0.0.0.0`                | Host to bind the proxy to                |
| `--port`    | `12346`                  | Port for the proxy to listen on          |

## Configuration

Point your VS Code Copilot settings to the proxy instead of the local LLM directly:

1. Start your local LLM server (e.g., llama.cpp on port `12345`).
2. Start the proxy, forwarding to your LLM:
   ```bash
   python main.py --target http://127.0.0.1:12345
   ```
3. Configure VS Code to use `http://127.0.0.1:12346` as the Copilot API endpoint.

## Other cache optimizations

1. [Keep tool count under 64](https://i.vizards.cc/why-deepseek-prompt-cache-keeps-missing-in-copilot-chat/) as this 
   automatically disables virtual tool mechanism
2. Disable skills

## Development

Use `Show Chat Debug View` to see what is being sent to the LLM.

## License

MIT
