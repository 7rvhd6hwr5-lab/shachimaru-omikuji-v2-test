import re

def panel_content(text, previous):
    marker = previous.rsplit('\n', 1)[-1]
    return text + '\n' + marker if re.fullmatch(r'omikuji-panel:[0-9a-f]{32}', marker) else text
