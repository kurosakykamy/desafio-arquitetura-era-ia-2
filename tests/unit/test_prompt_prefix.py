import math
from assistant.prompt import system_prompt, MANUAL

def test_system_prompt_keeps_stable_prefix_across_calls():
    a = system_prompt()
    b = system_prompt()
    prefix_len = 0
    for ca, cb in zip(a, b):
        if ca != cb:
            break
        prefix_len += 1
    assert prefix_len >= len(MANUAL)

def test_system_prompt_still_has_current_datetime():
    assert "Data e hora atual:" in system_prompt()
