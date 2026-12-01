"""Robots rules with longest-path matching, Allow ties and product groups."""
import re
from urllib.parse import quote, urlsplit


def octets(value):
    value = quote(value, safe="/%?:@!$&'()*+,;=-._~")
    def percent(match):
        number = int(match[1], 16)
        char = chr(number)
        return char if char.isascii() and (char.isalnum() or char in '-._~') else '%' + match[1].upper()
    return re.sub(r'%([0-9a-fA-F]{2})', percent, value)


class RobotsPolicy:
    def __init__(self, lines):
        self.groups = []
        agents, rules, delay = [], [], None
        directives = False
        for raw in [*lines, 'User-agent: __end__']:
            key, sep, value = raw.split('#', 1)[0].partition(':')
            if not sep:
                continue
            key, value = key.strip().lower(), value.strip()
            if key == 'user-agent':
                if agents and directives:
                    self.groups.append((agents, rules, delay))
                    agents, rules, delay, directives = [], [], None, False
                agents.append(value.lower())
            elif agents and key in {'allow', 'disallow', 'crawl-delay'}:
                directives = True
                if key == 'crawl-delay':
                    try:
                        number = float(value)
                        if 0 <= number <= 86400:
                            delay = number
                    except ValueError:
                        pass
                elif value and value.startswith(('/', '*')):
                    path = octets(value)
                    end = path.endswith('$')
                    if end:
                        path = path[:-1]
                    pattern = '^' + '.*'.join(re.escape(part) for part in path.split('*')) + ('$' if end else '')
                    specificity = len(re.sub(r'%[0-9A-F]{2}', 'x', path.replace('*', '')))
                    rules.append((re.compile(pattern), specificity, key == 'allow'))

    def selected(self, agent):
        agent = agent.lower()
        scored = [(max((len(a) if a != '*' else 0 for a in names if a == '*' or a in agent), default=-1), rules, delay)
                  for names, rules, delay in self.groups]
        score = max((row[0] for row in scored), default=-1)
        return [(rules, delay) for rank, rules, delay in scored if rank == score and score >= 0]

    def can_fetch(self, agent, url):
        parts = urlsplit(url)
        path = octets((parts.path or '/') + ('?' + parts.query if parts.query else ''))
        matches = [(size, allow) for rules, _ in self.selected(agent) for pattern, size, allow in rules if pattern.match(path)]
        return max(matches, default=(0, True))[1]

    def crawl_delay(self, agent):
        values = [delay for _, delay in self.selected(agent) if delay is not None]
        return max(values) if values else None
