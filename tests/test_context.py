from icm import ICM, Settings


def make(tmp_path, **kw):
    settings = Settings(context_limit=3000, reserved_output_tokens=1000, **kw)
    return ICM(str(tmp_path / "c.db"), settings)


def test_long_history_fits_and_keeps_system_and_last(tmp_path):
    messages = [{"role": "system", "content": "Ты помощник"}]
    for i in range(20):
        messages += [{"role": "user", "content": f"Вопрос {i}. " + "слово " * 200},
                     {"role": "assistant", "content": "Ответ " * 100}]
    messages.append({"role": "user", "content": "Последний вопрос"})
    result = make(tmp_path).build_context(messages)
    assert result.estimated_tokens <= 2000
    assert result.saved_tokens > 0
    assert result.messages[0]["content"].startswith("Ты помощник")
    assert result.messages[-1]["content"] == "Последний вопрос"
    assert [m["role"] for m in result.messages].count("system") == 1


def test_tool_results_stay_with_their_call(tmp_path):
    call = [{"id": "1", "type": "function", "function": {"name": "f", "arguments": "{}"}}]
    messages = []
    for i in range(8):
        messages += [{"role": "user", "content": f"q{i} " + "text " * 300},
                     {"role": "assistant", "content": None, "tool_calls": call},
                     {"role": "tool", "tool_call_id": "1", "content": "ok"}]
    roles = [m["role"] for m in make(tmp_path).build_context(messages).messages]
    assert roles.count("tool") == sum(r == "assistant" for r in roles)


def test_short_history_is_untouched(tmp_path):
    messages = [{"role": "user", "content": "привет"}]
    assert make(tmp_path).build_context(messages).messages == messages


def test_huge_single_message_is_truncated(tmp_path):
    result = make(tmp_path).build_context([{"role": "user", "content": "x y " * 9000}])
    assert result.estimated_tokens <= 2000 and result.warnings
