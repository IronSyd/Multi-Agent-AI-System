import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_agent_module(agent_name):
    agent_dir = ROOT / "agents" / agent_name
    sys.path.insert(0, str(agent_dir))
    module_path = agent_dir / "app.py"
    module_name = f"{agent_name}_app"
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module
