import pytest
from copilot_local_tweaks.filters import remove_session_log_line, remove_context_based_tags


# ── remove_session_log_line ──────────────────────────────────────────────

class TestRemoveSessionLogLine:

    def test_removes_line_containing_target(self):
        content = "line1\nVSCODE_TARGET_SESSION_LOG=/path/to/log\nline3"
        result = remove_session_log_line(content)
        assert "VSCODE_TARGET_SESSION_LOG" not in result
        assert "line1" in result
        assert "line3" in result

    def test_preserves_lines_without_target(self):
        content = "first line\nsecond line\nthird line"
        result = remove_session_log_line(content)
        assert result == content

    def test_case_insensitive_matching(self):
        content = "some text\nvscode_target_session_log=/lower/case\nmore text"
        result = remove_session_log_line(content)
        assert "vscode_target_session_log" not in result
        assert "some text" in result
        assert "more text" in result

    def test_empty_input_returns_empty(self):
        result = remove_session_log_line("")
        assert result == ""

    def test_no_match_returns_unchanged(self):
        content = "no session log here\njust normal content"
        result = remove_session_log_line(content)
        assert result == content


# ── remove_context_based_tags ────────────────────────────────────────────

class TestRemoveContextBasedTags:

    def test_compresses_workspace_info(self):
        content = (
            "<workspace_info>\n"
            "I am working in a workspace with the following folders:\n"
            "- /home/user/project\n"
            "- /home/user/other\n"
            "Some extra verbose content here\n"
            "</workspace_info>"
        )
        result = remove_context_based_tags(content)
        assert "- /home/user/project\n" in result
        assert "You can use tools to collect more context if needed." in result
        assert "Some extra verbose content here" not in result

    def test_replaces_user_memory(self):
        content = "<userMemory>Some long persistent notes that should be replaced.</userMemory>"
        result = remove_context_based_tags(content)
        assert "Use the memory tool to read or store persistent notes" in result
        assert "Some long persistent notes" not in result

    def test_replaces_session_memory(self):
        content = "<sessionMemory>In-progress notes for this session.</sessionMemory>"
        result = remove_context_based_tags(content)
        assert "Session memory can be retrieved using tools." in result
        assert "In-progress notes" not in result

    def test_replaces_repo_memory(self):
        content = "<repoMemory>Build commands and conventions.</repoMemory>"
        result = remove_context_based_tags(content)
        assert "Repository memory can be retrieved using tools." in result
        assert "Build commands" not in result

    def test_content_without_tags_unchanged(self):
        content = "Just some plain text with no special tags."
        result = remove_context_based_tags(content)
        assert result == content

    def test_multiple_tags_processed(self):
        content = (
            "<workspace_info>\n"
            "I am working in a workspace with the following folders:\n"
            "- /home/user/project\n"
            "extra stuff\n"
            "</workspace_info>\n"
            "<userMemory>old notes</userMemory>\n"
            "<sessionMemory>old session</sessionMemory>\n"
            "<repoMemory>old repo</repoMemory>"
        )
        result = remove_context_based_tags(content)
        assert "You can use tools to collect more context if needed." in result
        assert "Use the memory tool to read or store persistent notes" in result
        assert "Session memory can be retrieved using tools." in result
        assert "Repository memory can be retrieved using tools." in result
        assert "extra stuff" not in result
        assert "old notes" not in result
        assert "old session" not in result
        assert "old repo" not in result
