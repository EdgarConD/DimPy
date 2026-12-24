"""Run the examples of each README and compare what they print with its comments."""
import pathlib
import re

import pytest

for module in ("numpy", "scipy", "sympy", "uncertainties"):
    pytest.importorskip(module)
pytest.importorskip("pandas", minversion="2.1")

ROOT = pathlib.Path(__file__).parent.parent


@pytest.mark.parametrize("name", ["README.md", "README.es.md"])
def test_readme_examples(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", text, re.S)
    assert blocks

    printed = []
    namespace = {'print': lambda *args: printed.append(" ".join(map(str, args)))}
    for block in blocks:
        printed.clear()
        exec(block, namespace)
        # Every print has its expected output in a comment
        prints = [line for line in block.splitlines() if line.strip().startswith("print(")]
        assert printed == [line.split(" # ")[-1].strip() for line in prints]


def test_readmes_have_the_same_code():
    def code(name):
        text = (ROOT / name).read_text(encoding="utf-8")
        return [re.sub(r"\s+#.*", "", block) for block in re.findall(r"```python\n(.*?)```", text, re.S)]
    assert code("README.md") == code("README.es.md")
