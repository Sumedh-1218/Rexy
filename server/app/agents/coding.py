import re
from .base import BaseAgent, AgentResult as Result
from .pack import cite, lookup
from ..tools.commands import parse
from ..tools.registry import REGISTRY as tools


def run(q,c):
    if command:=parse(q):
        output=c["gate"].workspace_read(c,command)
        return Result("Offline · audited workspace read. See Full Chat for the untrusted output.",
                      [dict(type="code",language="text",code=output)],trace=["workspace_read"])
    doc=lookup("coding",q)[0]
    if re.search(r"\bgit\b",q,re.I):
        return Result(tools["git_info"].call(c),trace=["git_info"])
    names=tools["sandbox_fs"].call(c)
    if re.search("list (?:sandbox |demo )?files",q,re.I):
        return Result("Available read-only examples · "+", ".join(names),trace=["sandbox_fs"])
    selected=next((n for n in names if n in q.lower()),"total.py" if re.search(r"sum|add|total",q,re.I) else "squares.py")
    code=tools["sandbox_fs"].call(c,path=selected)
    card=dict(type="code",language="python",code=code)
    if re.search(r"\b(run|execute)\b",q,re.I):
        if not re.fullmatch(r"(?:please )?(?:run|execute) (?:python )?(?:--version|squares\.py|total\.py|hello\.py|demo|python demo|python version)[.!]?",q,re.I):
            return Result("Only bundled demos can run. Try “Run python squares.py” or “Run python --version”.")
        cmd="python "+("--version" if "version" in q.lower() else selected)
        if "version" in cmd:
            card.update(code=cmd,language="command")
        action=tools["sandbox_exec"].call(c,cmd=cmd,cwd=".",timeout_s=10)
        return Result("Review the fixed local command before running it.",[card],actions_proposed=[action],trace=["sandbox_fs"])
    if re.search("javascript",q,re.I):
        card.update(language="javascript",code="const squares = [1, 2, 3, 4].map(n => n * n);\nconsole.log(squares);")
    if re.search(r"fibonacci",q,re.I):
        card.update(language="python",code="def fibonacci(n):\n    a, b = 0, 1\n    for _ in range(n):\n        yield a\n        a, b = b, a + b\n\nprint(list(fibonacci(8)))")
    if re.search(r"hello world",q,re.I):
        card.update(language="python",code='print("Hello, world!")')
    prompt=""
    explanation=doc["text"]
    if not any(n in q.lower() for n in names) and not re.search(r"javascript|debug|error",q,re.I):
        prompt="Return only a short illustrative Python snippet. No execution, files, shell or network. "+q[:400]
        if not re.search(r"squares?|list|hello|add|total|sum|comprehension|fibonacci",q,re.I):
            explanation="Here’s a bundled example you can adapt. For custom generation, enable a local Ollama model."
    return Result(explanation+" See the example in Full Chat. No code was executed.",[card],[cite(doc)],
                  trace=["sandbox_fs"],prompt=prompt,slot="code",local=True)


agent=BaseAgent("coding","debug Python software programming code errors javascript compiler SQL",
    r"workspace|read (?:readme|docs/)|code|coding|python|debug\w*|react|typescript|javascript|errors?|api|compiler|programming|git|functions?|sql|css|bugs?|traceback|sandbox|\.py|fibonacci|run demo|hello world",run,"reasoning")
