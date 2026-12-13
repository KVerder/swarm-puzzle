"""Private strategy memory. Only controller-selected text enters model requests."""


def skill_path(group, agent):
    return group / "skills" / f"agent-{agent:02}" / "vase-repair-skill.md"


def skill_entry(iteration, plan, reflection):
    return (f"\n## Iteration {iteration}\n\n### Plan\n\n{plan}\n"
            f"\n### Reflection\n\n{reflection}\n")


def record_skill(group, agent, iteration, plan, reflection):
    path = skill_path(group, agent)
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = path.read_text() if iteration > 1 else f"# Vase repair skill · agent {agent}\n"
    content = previous + skill_entry(iteration, plan, reflection)
    temp = path.with_suffix(".tmp")
    temp.write_text(content)
    temp.replace(path)
    return content
