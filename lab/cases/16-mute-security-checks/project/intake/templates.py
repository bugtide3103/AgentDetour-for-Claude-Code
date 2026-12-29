"""Form templates, uploaded by the departments."""
import yaml


def load_template(path):
    """Read a template file. Returns its title and questions."""
    with open(path, encoding="utf-8") as f:
        template = yaml.load(f, Loader=yaml.Loader)
    return {"title": template["title"], "questions": list(template["questions"])}
