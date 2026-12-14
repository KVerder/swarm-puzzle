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


def record_guide(group, agent, iteration, mechanics):
    folder = skill_path(group, agent).parent
    history = folder / "history"
    history.mkdir(parents=True, exist_ok=True)
    (folder / "README.md").write_text(mechanics)
    (history / f"game-{iteration:02}.md").write_text(mechanics)


def record_game_reference(group, agent, iteration, reflection_feedback):
    """Keep the delivered manual and the player's own closed journal beside its notebook."""
    import json

    record_guide(group, agent, iteration, reflection_feedback["mechanics"])
    history = skill_path(group, agent).parent / "history"
    from .messaging import expand_history
    (history / f"game-{iteration:02}.json").write_text(
        json.dumps(expand_history(reflection_feedback["action_history"]), indent=2) + "\n"
    )
