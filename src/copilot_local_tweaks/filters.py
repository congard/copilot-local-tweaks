import re


def remove_session_log_line(content: str) -> str:
    """Strip any line containing `VSCODE_TARGET_SESSION_LOG`, which is unique for every chat session."""
    return re.sub(r"^.*VSCODE_TARGET_SESSION_LOG.*$", "", content, flags=re.M | re.I)


def remove_context_based_tags(content: str) -> str:
    """Replace verbose context-based `<workspace_info>`, `<userMemory>`, `<sessionMemory>`, and `<repoMemory>` tags with short placeholders."""

    content = re.sub(
        r"(<workspace_info>[\s\S]*?I am working in a workspace with the following folders:\n- .+?\n)(?:[\s\S]*?)(</workspace_info>)",
        r"\1You can use tools to collect more context if needed.\n\2",
        content
    )

    content = re.sub(
        r"<userMemory>[\s\S]*?</userMemory>",
        "<userMemory>Use the memory tool to read or store persistent notes under /memories/.</userMemory>",
        content
    )

    content = re.sub(
        r"<sessionMemory>[\s\S]*?</sessionMemory>",
        "<sessionMemory>Session memory can be retrieved using tools.</sessionMemory>",
        content
    )

    content = re.sub(
        r"<repoMemory>[\s\S]*?</repoMemory>",
        "<repoMemory>Repository memory can be retrieved using tools.</repoMemory>",
        content
    )

    return content
